"""Offline smoke test using only deterministic observations."""

from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import UUID

from app.config import Settings
from app.evidence.store import SQLiteStore
from app.schemas.signal import AbnormalSignal
from app.tools.fixtures import register_fixture
from app.tools.gateway import Gateway
from app.tools.registry import Observation, Registry, ToolRequest
from app.workflow.state import InvestigationState


def demo(path: Path):
    settings = Settings(_env_file=None, database_path=path)
    store = SQLiteStore(settings.database_path)
    state = InvestigationState(
        original_signal=AbnormalSignal(
            source="monitor",
            resource_id="orders",
            timestamp="2026-01-01T00:01:00Z",
            message="Latency increased",
        ),
        budget=settings.investigation_budget,
    )
    i = state.investigation_id
    registry = Registry()
    for n, (op, content) in enumerate(
        [
            ("logs", "HTTP 503 token=demo"),
            ("metrics", "latency_ms=2400"),
            ("schema", "order_id INTEGER"),
        ],
        1,
    ):
        register_fixture(
            registry,
            op,
            {
                "orders": [
                    Observation(
                        event_id=UUID(int=n),
                        locator=f"fixture:{op}",
                        timestamp="2026-01-01T00:00:00Z",
                        content=content,
                    )
                ]
            },
        )
    gateway = Gateway(state, registry, store, frozenset({"orders"}), settings)
    for op in ("logs", "metrics", "schema", "logs"):
        result = gateway.execute(
            ToolRequest(
                investigation_id=i, tool_id="fixture_" + op, operation=op, resource="orders"
            )
        )
        if not result.evidence:
            raise RuntimeError(result.error or "missing evidence")
    reopened = SQLiteStore(path)
    first = state.evidence_references[0].evidence_id
    return dict(
        calls=len(reopened.history(i)),
        facts=reopened.count(i),
        references=len(state.evidence_references),
        log_occurrences=len(reopened.history(i, evidence_id=first)),
        log=reopened.get(i, first).sanitized_content,
    )


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        print(demo(Path(directory) / "demo.db"))
