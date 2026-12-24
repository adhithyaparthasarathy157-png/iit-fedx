import hashlib
import json
import sqlite3
from contextlib import closing, contextmanager
from datetime import datetime
from pathlib import Path
from typing import Protocol
from uuid import UUID

from app.evidence.models import EvidenceRecord, EvidenceReference
from app.schemas.base import require_aware_utc
from app.schemas.enums import EvidenceSourceType
from app.tools.records import ToolCallRecord

_V1 = """
CREATE TABLE investigations(i TEXT PRIMARY KEY NOT NULL);
CREATE TABLE calls(i TEXT REFERENCES investigations, c TEXT, payload TEXT NOT NULL,
 PRIMARY KEY(i,c)) STRICT;
CREATE TABLE facts(i TEXT REFERENCES investigations,e TEXT,k TEXT NOT NULL,
 source TEXT NOT NULL,resource TEXT NOT NULL,event TEXT,origin TEXT NOT NULL,
 payload TEXT NOT NULL,PRIMARY KEY(i,e), UNIQUE(i,k),
 FOREIGN KEY(i,origin) REFERENCES calls(i,c)) STRICT;
CREATE TABLE occurrences(i TEXT,c TEXT,e TEXT,PRIMARY KEY(i,c,e),
 FOREIGN KEY(i,c) REFERENCES calls(i,c), FOREIGN KEY(i,e) REFERENCES facts(i,e)) STRICT;
CREATE INDEX chronology ON facts(i,event,e);
CREATE INDEX provenance ON occurrences(i,e);
PRAGMA user_version=1;
"""

_PLANS = """
CREATE TABLE plans(i TEXT REFERENCES investigations,p TEXT,payload TEXT NOT NULL,
 PRIMARY KEY(i,p)) STRICT;
CREATE TABLE plan_facts(i TEXT,p TEXT,e TEXT,PRIMARY KEY(i,p,e),
 FOREIGN KEY(i,p) REFERENCES plans(i,p), FOREIGN KEY(i,e) REFERENCES facts(i,e)) STRICT;
PRAGMA user_version=2;
"""

_RUNS = """
CREATE TABLE checkpoints(i TEXT,seq INTEGER,p TEXT,payload TEXT NOT NULL,digest TEXT NOT NULL,
 PRIMARY KEY(i,seq), FOREIGN KEY(i,p) REFERENCES plans(i,p)) STRICT;
PRAGMA user_version=3;
"""

_REPORTS = """
CREATE TABLE reports(i TEXT PRIMARY KEY NOT NULL REFERENCES investigations(i),
 payload TEXT NOT NULL) STRICT;
PRAGMA user_version=4;
"""


class EvidenceRepository(Protocol):
    def history(self, investigation_id: UUID, *, limit: int = 100) -> list[ToolCallRecord]: ...
    def start(self, investigation_id: UUID) -> None: ...
    def _record(self, call: ToolCallRecord, records: list[EvidenceRecord]) -> ToolCallRecord: ...
    def get(self, investigation_id: UUID, evidence_id: UUID) -> EvidenceRecord | None: ...


def stamp(value: datetime | None) -> str | None:
    return require_aware_utc(value).isoformat(timespec="microseconds") if value else None


def page(limit: int, offset: int):
    if not 1 <= limit <= 1000 or offset < 0:
        raise ValueError("invalid page")
    return limit, offset


def schema(db):
    return db.execute(
        "SELECT type,name,sql FROM sqlite_master WHERE name NOT GLOB 'sqlite_*' ORDER BY type,name"
    ).fetchall()


def checked_fact(row) -> EvidenceRecord:
    fact = EvidenceRecord.model_validate_json(row["payload"])
    if (
        fact.event_id is None
        or str(fact.investigation_id) != row["i"]
        or str(fact.evidence_id) != row["e"]
        or str(fact.tool_call_id) != row["origin"]
        or fact.deduplication_key != row["k"]
        or fact.source_type != row["source"]
        or fact.resource_id != row["resource"]
        or stamp(fact.event_timestamp) != row["event"]
    ):
        raise ValueError("inconsistent evidence")
    return fact


class SQLiteStore:
    def __init__(self, path: Path):
        self.path = path.resolve()
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connection() as db:
            db.execute("BEGIN IMMEDIATE")
            version = db.execute("PRAGMA user_version").fetchone()[0]
            versions = (
                "",
                _V1,
                _V1 + _PLANS,
                _V1 + _PLANS + _RUNS,
                _V1 + _PLANS + _RUNS + _REPORTS,
            )
            if version not in range(len(versions)):
                raise ValueError("unsupported evidence database")
            with closing(sqlite3.connect(":memory:")) as expected:
                expected.row_factory = sqlite3.Row
                expected.executescript(versions[version])
                if schema(db) != schema(expected):
                    raise ValueError("unsupported evidence database")
            for migration in (_V1, _PLANS, _RUNS, _REPORTS)[version:]:
                for statement in migration.strip().split(";"):
                    if statement.strip():
                        db.execute(statement)

    def _record_plan(self, plan):
        with self._connection() as db:
            db.execute("BEGIN IMMEDIATE")
            if self._latest(db, str(plan.investigation_id)):
                raise ValueError("controller owns investigation")
            self._insert_plan(db, plan)

    @staticmethod
    def _insert_plan(db, plan):
        i, p = str(plan.investigation_id), str(plan.plan_id)
        db.execute("INSERT INTO plans VALUES(?,?,?)", (i, p, plan.model_dump_json()))
        db.executemany(
            "INSERT INTO plan_facts VALUES(?,?,?)", [(i, p, str(e)) for e in plan.references()]
        )

    @staticmethod
    def _latest(db, i):
        return db.execute(
            "SELECT * FROM checkpoints WHERE i=? ORDER BY seq DESC LIMIT 1", (i,)
        ).fetchone()

    def checkpoint(self, investigation_id: UUID):
        from app.workflow.execution import Checkpoint

        with self._connection() as db:
            row = self._latest(db, str(investigation_id))
            if not row:
                return None
            value = Checkpoint.model_validate_json(row["payload"])
            if (
                hashlib.sha256(row["payload"].encode()).hexdigest() != row["digest"]
                or value.investigation_id != investigation_id
                or value.sequence != row["seq"]
                or str(value.plan_id) != row["p"]
            ):
                raise ValueError("invalid checkpoint integrity or identity")
            return value

    def _advance(self, previous, current, new_plan=None):
        """Compare and append under a writer lock. Never hold the lock across a read."""
        i = str(current.investigation_id)
        with self._connection() as db:
            db.execute("BEGIN IMMEDIATE")
            last = self._latest(db, i)
            latest_plan = db.execute(
                "SELECT p FROM plans WHERE i=? ORDER BY rowid DESC LIMIT 1", (i,)
            ).fetchone()
            count = db.execute("SELECT count(*) FROM calls WHERE i=?", (i,)).fetchone()[0]
            if (
                current.sequence != (last["seq"] + 1 if last else 0)
                or (last["payload"] if last else None)
                != (previous.model_dump_json() if previous else None)
                or not latest_plan
                or latest_plan[0] != str(previous.plan_id if previous else current.plan_id)
                or count != current.call_count
            ):
                raise ValueError("conflicting investigation snapshot")
            if new_plan:
                self._insert_plan(db, new_plan)
            payload = current.model_dump_json()
            db.execute(
                "INSERT INTO checkpoints VALUES(?,?,?,?,?)",
                (
                    i,
                    current.sequence,
                    str(current.plan_id),
                    payload,
                    hashlib.sha256(payload.encode()).hexdigest(),
                ),
            )

    def get_plan(self, investigation_id: UUID, plan_id: UUID):
        from app.hypotheses.plan import InvestigationPlan

        keys = str(investigation_id), str(plan_id)
        with self._connection() as db:
            row = db.execute("SELECT payload FROM plans WHERE i=? AND p=?", keys).fetchone()
            if not row:
                return None
            plan = InvestigationPlan.model_validate_json(row[0])
            links = db.execute("SELECT e FROM plan_facts WHERE i=? AND p=?", keys)
            if (
                plan.investigation_id != investigation_id
                or plan.plan_id != plan_id
                or plan.references() != {UUID(r[0]) for r in links}
            ):
                raise ValueError("invalid plan links")
        for key in plan.references():
            if self.get(investigation_id, key) is None:
                raise ValueError("missing plan evidence")
        return plan

    @contextmanager
    def _connection(self):
        with closing(sqlite3.connect(self.path, timeout=3)) as db, db:
            db.execute("PRAGMA foreign_keys=ON")
            db.row_factory = sqlite3.Row
            yield db

    def start(self, investigation_id: UUID) -> None:
        with self._connection() as db:
            db.execute("INSERT INTO investigations VALUES(?)", (str(investigation_id),))

    def _record(self, call: ToolCallRecord, records: list[EvidenceRecord]) -> ToolCallRecord:
        if call.retrieved_evidence:
            raise ValueError("references must be resolved by storage")
        i, c = str(call.investigation_id), str(call.tool_call_id)
        refs = {}
        with self._connection() as db:
            db.execute("INSERT INTO calls VALUES(?,?,?)", (i, c, call.model_dump_json()))
            for item in records:
                if (
                    item.event_id is None
                    or call.budget_consumed != 1
                    or item.investigation_id != call.investigation_id
                    or item.tool_call_id != call.tool_call_id
                    or item.retrieval_tool != call.tool_name
                    or item.tool_version != call.tool_version
                    or item.resource_id != call.resource_id
                    or call.execution_status.value not in {"succeeded", "partial"}
                ):
                    raise ValueError("invalid provenance")
                key = item.deduplication_key
                db.execute(
                    """INSERT INTO facts VALUES(?,?,?,?,?,?,?,?)
                    ON CONFLICT(i,k) DO NOTHING""",
                    (
                        i,
                        str(item.evidence_id),
                        key,
                        item.source_type,
                        item.resource_id,
                        stamp(item.event_timestamp),
                        c,
                        item.model_dump_json(),
                    ),
                )
                row = db.execute("SELECT * FROM facts WHERE i=? AND k=?", (i, key)).fetchone()
                e = str(checked_fact(row).evidence_id)
                if e not in refs:
                    db.execute("INSERT INTO occurrences VALUES(?,?,?)", (i, c, e))
                    refs[e] = EvidenceReference(evidence_id=e)
            saved = ToolCallRecord.model_validate(
                {**call.model_dump(), "retrieved_evidence": list(refs.values())}
            )
            db.execute(
                "UPDATE calls SET payload=? WHERE i=? AND c=?", (saved.model_dump_json(), i, c)
            )
        return saved

    def get(self, investigation_id: UUID, evidence_id: UUID) -> EvidenceRecord | None:
        with self._connection() as db:
            row = db.execute(
                "SELECT * FROM facts WHERE i=? AND e=?",
                (str(investigation_id), str(evidence_id)),
            ).fetchone()
            return checked_fact(row) if row else None

    def count(self, investigation_id: UUID) -> int:
        with self._connection() as db:
            return db.execute(
                "SELECT count(*) FROM facts WHERE i=?", (str(investigation_id),)
            ).fetchone()[0]

    def report_summaries(self):
        """Project only history fields. Never load tool payloads into the dashboard."""
        with self._connection() as db:
            rows = db.execute("""
                SELECT i AS investigation_id,
                  json_extract(payload, '$.original_signal.resource_id') AS resource,
                  json_extract(payload, '$.diagnosis.created') AS created,
                  json_extract(payload, '$.incident_status') AS outcome,
                  json_extract(payload, '$.severity') AS severity,
                  json_extract(payload, '$.failure_domains') AS domains,
                  json_extract(payload, '$.execution_duration_ms') AS duration,
                  json_extract(payload, '$.execution.reasoning_mode') AS mode
                FROM reports ORDER BY created DESC, i
            """).fetchall()
        return [dict(dict(row), domains=json.loads(row["domains"])) for row in rows]

    def usage_totals(self) -> dict[str, int]:
        """Aggregate public usage counters without loading full historical reports."""
        with self._connection() as db:
            row = db.execute("""
                SELECT
                  coalesce(sum(json_extract(payload, '$.execution.usage.model_calls')), 0),
                  coalesce(sum(json_extract(payload, '$.execution.usage.token_usage')), 0),
                  coalesce(sum(json_extract(payload, '$.execution.usage.estimated_token_usage')), 0)
                FROM reports
            """).fetchone()
        return {"model_calls": row[0], "reported_tokens": row[1], "estimated_tokens": row[2]}

    def save_report(self, report) -> None:
        from app.workflow.diagnose import Report

        report = Report.model_validate(report.model_dump())
        with self._connection() as db:
            if not db.execute(
                "SELECT 1 FROM investigations WHERE i=?", (str(report.investigation_id),)
            ).fetchone():
                raise ValueError("report investigation does not exist")
            db.execute(
                "INSERT INTO reports VALUES(?,?)",
                (str(report.investigation_id), report.model_dump_json()),
            )

    def get_report(self, investigation_id: UUID):
        from app.workflow.diagnose import Report

        with self._connection() as db:
            row = db.execute(
                "SELECT payload FROM reports WHERE i=?", (str(investigation_id),)
            ).fetchone()
        if not row:
            return None
        report = Report.model_validate_json(row[0])
        if report.investigation_id != investigation_id:
            raise ValueError("report identity mismatch")
        return report

    def list_evidence(
        self,
        investigation_id: UUID,
        *,
        source: EvidenceSourceType | None = None,
        resource: str | None = None,
        start: datetime | None = None,
        end: datetime | None = None,
        call_id: UUID | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[EvidenceRecord]:
        sql = "SELECT * FROM facts f WHERE i=?"
        args = [str(investigation_id)]
        for predicate, value in (
            ("source=?", source),
            ("resource=?", resource),
            ("event>=?", stamp(start)),
            ("event<?", stamp(end)),
            (
                "e IN (SELECT e FROM occurrences WHERE i=f.i AND c=?)",
                str(call_id) if call_id else None,
            ),
        ):
            if value is not None:
                sql += " AND " + predicate
                args.append(value)
        sql += " ORDER BY event NULLS LAST,e LIMIT ? OFFSET ?"
        with self._connection() as db:
            return [checked_fact(r) for r in db.execute(sql, (*args, *page(limit, offset)))]

    def history(
        self,
        investigation_id: UUID,
        *,
        evidence_id: UUID | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[ToolCallRecord]:
        sql = """SELECT i,c,payload,
            (SELECT group_concat(e) FROM occurrences WHERE i=a.i AND c=a.c) AS links
            FROM calls a WHERE i=?"""
        args = [str(investigation_id)]
        if evidence_id:
            sql += " AND c IN (SELECT c FROM occurrences WHERE i=a.i AND e=?)"
            args.append(str(evidence_id))
        sql += " ORDER BY rowid LIMIT ? OFFSET ?"
        with self._connection() as db:
            calls = []
            for row in db.execute(sql, (*args, *page(limit, offset))):
                call = ToolCallRecord.model_validate_json(row["payload"])
                links = row["links"].split(",") if row["links"] else []
                if (
                    call.investigation_id != investigation_id
                    or str(call.tool_call_id) != row["c"]
                    or sorted(str(r.evidence_id) for r in call.retrieved_evidence) != sorted(links)
                ):
                    raise ValueError("inconsistent audit")
                calls.append(call)
            return calls
