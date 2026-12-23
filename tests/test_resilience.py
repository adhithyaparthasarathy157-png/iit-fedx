import sqlite3
import time

import pytest

from app.adapters.catalog import Catalog
from app.assessment.engine import assess
from app.assessment.models import Policy
from app.config import Settings
from app.demo_diagnosis import finish, prepare
from app.hypotheses.planner import plan
from app.tools.registry import Registry, ScopedReader, ToolRequest
from app.workflow.controller import investigate, resume
from app.workflow.diagnose import diagnose


def context(root):
    return prepare(
        root,
        {"quality": [dict(check="shape", observed=1, outcome="failed")], "schema": []},
        [("quality", "dispatch")],
    )


def test_sqlite_writer_lock(tmp_path):
    state, store, gateway = context(tmp_path)
    policy = Policy(as_of="2026-04-01T11:02:00Z")
    p = plan(state, store, gateway, policy, assess(state, store, policy))
    with store._connection() as db:
        db.execute("BEGIN IMMEDIATE")
        with pytest.raises(sqlite3.OperationalError, match="locked"):
            investigate(state, store, gateway, p)
    assert state.usage.tool_calls == 1 and store.checkpoint(state.investigation_id) is None
    assert investigate(state, store, gateway, p).usage.tool_calls == 2


def test_repeated_timeouts_do_not_publish(tmp_path):
    for n in range(2):
        root = tmp_path / str(n)
        root.mkdir()
        ctx = context(root)
        state, store, gateway = ctx
        spec, _ = gateway._entries["audit_schema"]

        def late(*args):
            time.sleep(0.06)
            return b'{"records":[]}'

        gateway._entries["audit_schema"] = (
            spec.model_copy(update={"timeout": 0.005}),
            ScopedReader(late),
        )
        report = finish(ctx)
        time.sleep(0.08)
        assert report.execution.reason == "timeout"
        assert len(report.execution.steps) == 1 and store.count(state.investigation_id) == 1
        assert len(store.history(state.investigation_id)) == 2


def test_pending_cannot_be_diagnosed_or_retried(tmp_path, monkeypatch):
    state, store, gateway = context(tmp_path)

    def crash(_):
        raise KeyboardInterrupt

    monkeypatch.setattr(gateway, "execute", crash)
    with pytest.raises(KeyboardInterrupt):
        finish((state, store, gateway))
    with pytest.raises(ValueError):
        diagnose(store, state.investigation_id, state.original_signal)
    registry = Registry()
    root = tmp_path / "input"
    Catalog.load(root).register(registry, root, store.path)
    for _ in range(2):
        cp = resume(
            store,
            state.investigation_id,
            state.original_signal,
            registry,
            frozenset({"dispatch"}),
            Settings(_env_file=None),
        )
        assert cp.reason == "outcome_unknown"
    assert len(store.history(state.investigation_id)) == 1


def test_failed_persistence_and_safe_render(tmp_path):
    ctx = context(tmp_path)
    with ctx[1]._connection() as db:
        db.execute("""CREATE TRIGGER break_calls BEFORE INSERT ON calls
            BEGIN SELECT RAISE(ABORT,'private_fixture'); END""")
    with pytest.raises(ValueError, match="unverified investigation history"):
        finish(ctx)
    cp = ctx[1].checkpoint(ctx[0].investigation_id)
    assert cp.reason == "outcome_unknown" and "private_fixture" not in cp.model_dump_json()


def test_invalid_requests_never_reach_reader(tmp_path):
    state, store, gateway = context(tmp_path)
    for params in [{"operation": "deploy"}, {"limit": -3}, {"path": "outside"}]:
        result = gateway.execute(
            ToolRequest(
                investigation_id=state.investigation_id,
                operation="schema",
                tool_id="audit_schema",
                resource="dispatch",
                parameters=params,
            )
        )
        assert result.status == "rejected" and not result.evidence
    assert state.usage.tool_calls == 1 and store.count(state.investigation_id) == 1


def test_bad_fact_replay(tmp_path):
    ctx = context(tmp_path)
    r = finish(ctx)
    with ctx[1]._connection() as db:
        db.execute("UPDATE facts SET payload=json_set(payload,'$.sanitized_content','changed')")
    with pytest.raises(ValueError):
        diagnose(ctx[1], r.investigation_id, ctx[0].original_signal)
