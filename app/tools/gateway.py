import sqlite3
import time
from concurrent.futures import ThreadPoolExecutor, wait
from datetime import UTC, datetime, timedelta
from threading import BoundedSemaphore, Lock
from uuid import uuid4

import structlog
from pydantic import ValidationError

from app.config import Settings
from app.evidence.models import EvidenceRecord
from app.evidence.store import EvidenceRepository
from app.schemas.enums import ToolExecutionStatus as Status
from app.tools.records import ToolCallRecord
from app.tools.registry import OPERATIONS, Registry, ToolRequest, ToolResult, authorize
from app.workflow.state import InvestigationState

_WORKERS = 8
_slots = BoundedSemaphore(_WORKERS)
_pool = ThreadPoolExecutor(max_workers=_WORKERS, thread_name_prefix="fixture")
_log = structlog.get_logger(__name__)


class Gateway:
    """One trusted investigation context. Only execute is an agent-facing operation."""

    def __init__(
        self,
        state: InvestigationState,
        registry: Registry,
        store: EvidenceRepository,
        resources: frozenset[str],
        settings: Settings,
        clock=time.monotonic,
    ):
        if state.termination_reason or state.usage.tool_calls or state.tool_calls or not resources:
            raise ValueError("fresh investigation and resource scope required")
        self._state = state
        self._id = state.investigation_id
        self._entries = registry.snapshot()
        self._store = store
        self._resources = frozenset(resources)
        self._clock = clock
        self._lock = Lock()
        self._remaining = min(state.budget.max_tool_calls, settings.investigation_max_tool_calls)
        self._deadline = clock() + min(
            state.budget.max_elapsed_seconds, settings.investigation_max_elapsed_seconds
        )
        self._limit = settings.max_records
        self._bytes = settings.max_response_bytes
        store.start(self._id)

    def _seconds(self):
        return max(0, self._deadline - self._clock())

    def execute(self, request: ToolRequest) -> ToolResult:
        start = datetime.now(UTC)
        tick = self._clock()
        entry = self._entries.get(request.tool_id)
        spec = entry[0] if entry else None
        scoped = bool(
            spec
            and request.resource in self._resources
            and request.resource in spec.allowed_resource_patterns
        )
        call_id = uuid4()
        attempted = False
        params = {}

        def finish(status, error=None, records=None, truncated=False):
            duration = max(0, round((self._clock() - tick) * 1000))
            end = start + timedelta(milliseconds=duration)
            call = ToolCallRecord(
                tool_call_id=call_id,
                request_id=request.request_id,
                investigation_id=self._id,
                tool_name=spec.tool_name if spec else "unknown",
                tool_version=spec.version if spec else "unknown",
                operation=request.operation if request.operation in OPERATIONS else "unknown",
                resource_id=request.resource if scoped else None,
                sanitized_parameters=params,
                started_at=start,
                ended_at=end,
                execution_status=status,
                execution_duration_ms=duration,
                sanitized_error=error,
                budget_consumed=int(attempted),
                truncated=truncated,
            )
            with self._lock:
                try:
                    call = self._store._record(call, records or [])
                except (sqlite3.Error, ValueError):
                    status, error = Status.FAILED, "persistence_failed"
                    call = call.model_copy(
                        update={"execution_status": status, "sanitized_error": error}
                    )
                    try:
                        call = self._store._record(call, [])
                    except (sqlite3.Error, ValueError):
                        _log.error("audit_unavailable", call_id=str(call_id))
                self._state.tool_calls.append(call)
                known = {r.evidence_id for r in self._state.evidence_references}
                self._state.evidence_references.extend(
                    r for r in call.retrieved_evidence if r.evidence_id not in known
                )
                remaining = self._remaining
            return ToolResult(
                request_id=request.request_id,
                investigation_id=self._id,
                tool_id=call.tool_name,
                tool_call_id=call_id,
                status=status,
                error=error,
                evidence=call.retrieved_evidence,
                duration_ms=duration,
                retrieved_at=end,
                partial=status == Status.PARTIAL,
                truncated=truncated,
                remaining_calls=remaining,
                remaining_seconds=self._seconds(),
            )

        if request.investigation_id != self._id or self._state.investigation_id != self._id:
            return finish(Status.DENIED, "invalid_context")
        if not entry:
            return finish(Status.DENIED, "unknown_tool")
        spec, reader = entry
        authorize(spec)
        if request.operation != spec.operation:
            return finish(Status.DENIED, "invalid_operation")
        if not scoped:
            return finish(Status.DENIED, "outside_scope")
        try:
            validated = spec.input_schema.model_validate(request.parameters, strict=True)
        except ValidationError:
            return finish(Status.DENIED, "invalid_parameters")
        params = {"limit": validated.limit}
        if self._state.termination_reason:
            return finish(Status.DENIED, "context_closed")
        with self._lock:
            if self._remaining and self._seconds():
                attempted = True
                self._remaining -= 1
                self._state.usage.tool_calls += 1
        if not attempted:
            return finish(
                Status.BUDGET_EXHAUSTED, "call_limit" if not self._remaining else "elapsed_limit"
            )

        deadline = min(self._deadline, self._clock() + spec.timeout)
        # Hold capacity until the reader exits, even if its caller times out.
        if not _slots.acquire(blocking=False):
            return finish(Status.FAILED, "reader_capacity")
        try:
            future = _pool.submit(reader, request.resource, validated)
        except RuntimeError:
            _slots.release()
            return finish(Status.FAILED, "reader_unavailable")
        future.add_done_callback(lambda _: _slots.release())
        done, _ = wait([future], timeout=max(0, deadline - self._clock()))
        if not done or self._clock() >= deadline:
            return finish(Status.TIMEOUT, "deadline")
        if future.exception() is not None:
            return finish(Status.FAILED, "reader_failed")
        raw = future.result()
        if not isinstance(raw, bytes):
            return finish(Status.FAILED, "invalid_output")
        if len(raw) > self._bytes:
            return finish(Status.FAILED, "response_too_large", truncated=True)
        try:
            batch = spec.output_schema.model_validate_json(raw, strict=True)
            cap = min(self._limit, validated.limit)
            truncated = batch.truncated or len(batch.records) > cap
            retrieved = datetime.now(UTC)
            records = [
                EvidenceRecord.from_retrieval(
                    investigation_id=self._id,
                    tool_call_id=call_id,
                    tool_version=spec.version,
                    retrieval_tool=spec.tool_name,
                    source_type=OPERATIONS[spec.operation][1],
                    resource_id=request.resource,
                    event_id=row.event_id,
                    event_timestamp=row.timestamp,
                    retrieved_at=retrieved,
                    raw_content=row.content,
                    source_locator=row.locator,
                    provenance_metadata=row.metadata,
                )
                for row in batch.records[:cap]
            ]
        except (ValueError, RecursionError, OverflowError):
            return finish(Status.FAILED, "invalid_output")
        if not self._seconds():
            return finish(Status.TIMEOUT, "deadline")
        return finish(
            Status.PARTIAL if truncated or batch.partial else Status.SUCCESS,
            records=records,
            truncated=truncated,
        )
