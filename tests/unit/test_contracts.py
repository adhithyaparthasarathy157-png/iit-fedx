from __future__ import annotations

from datetime import UTC, datetime, timedelta, timezone
from uuid import uuid4

import pytest
from pydantic import ValidationError

from app.dependencies.models import DependencyEdge, DependencyNode
from app.evidence.models import EvidenceRecord, EvidenceReference
from app.hypotheses.models import ConfidenceAssessment, Hypothesis
from app.schemas.enums import (
    DependencyRelationship,
    EvidenceSourceType,
    FailureDomain,
    HypothesisStatus,
    IncidentStatus,
    Severity,
    TerminationReason,
)
from app.schemas.signal import AbnormalSignal
from app.timeline.models import TimelineEvent
from app.tools.records import ToolCallRecord
from app.workflow.diagnosis import CausalClaim, RootCauseDiagnosis
from app.workflow.report import IncidentReport
from app.workflow.state import InvestigationBudget, InvestigationState


def signal_at(timestamp: datetime) -> AbnormalSignal:
    return AbnormalSignal(
        source="cloud-monitoring",
        timestamp=timestamp,
        resource_id="projects/demo/jobs/daily-load",
        message="daily-load error rate crossed threshold",
        observed_metrics={"error_rate": 0.17},
        correlation_ids={"trace_id": "trace-123"},
        source_metadata={"region": "us-central1"},
    )


def make_evidence(investigation_id: object) -> EvidenceRecord:
    return EvidenceRecord.from_retrieval(
        investigation_id=investigation_id,
        source_type=EvidenceSourceType.LOG,
        source_locator="gs://safe-bucket/airflow/task.log",
        raw_content="Permission denied while reading source table",
        retrieval_tool="read_logs",
        event_timestamp=datetime(2026, 12, 23, 9, 30, tzinfo=UTC),
    )


def test_valid_signal_creation_and_secret_sanitization() -> None:
    signal = AbnormalSignal(
        source="alert-manager",
        timestamp=datetime(2026, 12, 23, 9, 30, tzinfo=UTC),
        resource_id="service/orders",
        message="authorization: Bearer synthetic-token-value",
    )

    assert signal.source == "alert-manager"
    assert "synthetic-token-value" not in signal.message
    assert "[REDACTED]" in signal.message


@pytest.mark.parametrize(
    "payload",
    [
        {
            "source": "monitor",
            "timestamp": datetime(2026, 1, 1),
            "resource_id": "x",
            "message": "y",
        },
        {
            "source": "",
            "timestamp": datetime(2026, 1, 1, tzinfo=UTC),
            "resource_id": "x",
            "message": "y",
        },
    ],
)
def test_invalid_signal_is_rejected(payload: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        AbnormalSignal.model_validate(payload)


def test_timestamps_are_normalized_to_utc() -> None:
    signal = signal_at(
        datetime(2026, 12, 23, 15, 0, tzinfo=timezone(timedelta(hours=5, minutes=30)))
    )

    assert signal.timestamp == datetime(2026, 12, 23, 9, 30, tzinfo=UTC)


def test_evidence_is_immutable_traceable_and_serializable() -> None:
    investigation_id = uuid4()
    evidence = make_evidence(investigation_id)

    assert evidence.deduplication_key.startswith(str(investigation_id))
    assert EvidenceRecord.model_validate_json(evidence.model_dump_json()) == evidence
    invalid_payload = evidence.model_dump()
    invalid_payload["content_integrity_hash"] = "0" * 64
    with pytest.raises(ValidationError):
        EvidenceRecord(**invalid_payload)


def test_hypothesis_rejects_overlapping_evidence_and_supports_state() -> None:
    evidence_id = uuid4()
    with pytest.raises(ValidationError):
        Hypothesis(
            description="The service account lost access.",
            supporting_evidence_ids=[evidence_id],
            contradictory_evidence_ids=[evidence_id],
        )

    hypothesis = Hypothesis(
        description="The service account lost access.",
        proposed_failure_domain=FailureDomain.AUTHORIZATION,
        status=HypothesisStatus.INVESTIGATING,
        confidence=ConfidenceAssessment(level="low", rationale="One matching log entry."),
    )
    assert hypothesis.status is HypothesisStatus.INVESTIGATING


def test_budget_rejects_non_positive_limits() -> None:
    with pytest.raises(ValidationError):
        InvestigationBudget(max_tool_calls=0)


def test_tool_call_record_requires_truthful_duration_and_sanitizes_parameters() -> None:
    started_at = datetime(2026, 12, 23, 9, 30, tzinfo=UTC)
    record = ToolCallRecord(
        tool_name="read_logs",
        investigation_id=uuid4(),
        sanitized_parameters={"authorization": "Bearer synthetic-token"},
        started_at=started_at,
        ended_at=started_at + timedelta(milliseconds=250),
        execution_status="succeeded",
        execution_duration_ms=250,
    )

    assert record.sanitized_parameters["authorization"] == "[REDACTED]"
    with pytest.raises(ValidationError):
        ToolCallRecord(
            **record.model_dump(exclude={"execution_duration_ms"}),
            execution_duration_ms=1,
        )


def test_verified_causal_claim_requires_evidence() -> None:
    with pytest.raises(ValidationError):
        CausalClaim(description="An unsupported claim.", verification_status="verified")


def test_investigation_state_is_json_serializable() -> None:
    state = InvestigationState(original_signal=signal_at(datetime(2026, 12, 23, 9, 30, tzinfo=UTC)))

    graph_state = state.to_graph_state()
    restored = InvestigationState.model_validate(graph_state)
    assert restored.investigation_id == state.investigation_id
    assert restored.original_signal.timestamp.tzinfo == UTC


def test_incident_report_serializes_evidence_timeline_and_dependencies() -> None:
    signal = signal_at(datetime(2026, 12, 23, 9, 30, tzinfo=UTC))
    state = InvestigationState(original_signal=signal)
    evidence = make_evidence(state.investigation_id)
    reference = EvidenceReference(
        evidence_id=evidence.evidence_id, relevance_note="Shows the denied operation."
    )
    upstream = DependencyNode(resource_name="raw.orders", resource_type="bigquery_table")
    downstream = DependencyNode(resource_name="daily-load", resource_type="airflow_task")
    edge = DependencyEdge(
        source_node_id=upstream.node_id,
        target_node_id=downstream.node_id,
        relationship_type=DependencyRelationship.DATA_FLOW,
        evidence_references=[reference],
        relationship_confidence=ConfidenceAssessment(rationale="Observed in task configuration."),
    )
    timeline_event = TimelineEvent(
        timestamp=signal.timestamp,
        description="First threshold breach observed.",
        evidence_references=[reference],
    )
    diagnosis = RootCauseDiagnosis(
        root_cause_description=None,
        confidence=ConfidenceAssessment(rationale="Evidence remains incomplete."),
        missing_evidence=["IAM policy evaluation"],
    )
    report = IncidentReport(
        investigation_id=state.investigation_id,
        original_signal=signal,
        incident_status=IncidentStatus.INCONCLUSIVE,
        severity=Severity.UNKNOWN,
        diagnosis=diagnosis,
        timeline=[timeline_event],
        dependency_nodes=[upstream, downstream],
        dependency_edges=[edge],
        evidence_references=[reference],
        missing_evidence=["IAM policy evaluation"],
        investigation_summary="The report is intentionally inconclusive.",
        usage_summary=state.usage,
        termination_reason=TerminationReason.INSUFFICIENT_EVIDENCE,
    )

    restored = IncidentReport.model_validate_json(report.model_dump_json())
    assert restored.diagnosis is not None
    assert restored.dependency_edges[0].source_node_id == upstream.node_id
    for patch in ({"dependency_nodes": []}, {"evidence_references": []}):
        with pytest.raises(ValidationError):
            IncidentReport.model_validate(report.model_dump() | patch)


def test_verified_diagnosis_requires_verified_links():
    ref = EvidenceReference(evidence_id=uuid4())
    claim = CausalClaim(description="test")
    with pytest.raises(ValidationError):
        RootCauseDiagnosis(
            root_cause_description="test",
            causal_claims=[claim],
            verification_status="verified",
            confidence=ConfidenceAssessment(rationale="test"),
        )
    with pytest.raises(ValidationError):
        CausalClaim(description="test", supporting_evidence=[ref], contradictory_evidence=[ref])
