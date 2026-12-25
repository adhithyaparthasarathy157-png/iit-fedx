from types import SimpleNamespace
from uuid import uuid4

from app.remediation.models import ChangePreview, Recommendation
from app.remediation.safety import assess_proposal
from app.schemas.enums import VerificationStatus


def case(*, cited=None, target="service-x", domains=("other",), contradictory=()):
    investigation_id = uuid4()
    evidence_id = uuid4()
    cited = [evidence_id] if cited is None else cited
    root_claim = SimpleNamespace(
        role="originating_root_cause",
        verification_status=VerificationStatus.VERIFIED,
        supporting_evidence=[SimpleNamespace(evidence_id=evidence_id)],
        contradictory_evidence=[SimpleNamespace(evidence_id=i) for i in contradictory],
    )
    diagnosis = SimpleNamespace(
        investigation_id=investigation_id,
        originating_resource="service-x",
        affected_resources=["service-x"],
        resolution="supported",
        verification_status=VerificationStatus.VERIFIED,
        causal_claims=[root_claim],
        contradictory=[SimpleNamespace(evidence_id=i) for i in contradictory],
    )
    report = SimpleNamespace(
        investigation_id=investigation_id,
        assessment=SimpleNamespace(
            investigation_id=investigation_id,
            observed_impact=("Operation failed",),
        ),
        diagnosis=diagnosis,
        original_signal=SimpleNamespace(resource_id="service-x"),
        evidence_references=[
            SimpleNamespace(evidence_id=evidence_id),
            *(SimpleNamespace(evidence_id=item) for item in contradictory),
        ],
        dependency_nodes=[],
        dependency_edges=[],
        impacts=[],
        failure_domains=domains,
        timeline=[],
    )
    recommendation = Recommendation(
        title="Restore compatible input handling",
        objective="Remove the verified operation failure.",
        target_resource=target,
        affected_component="Input handling",
        verified_problem="The input operation failed for the verified cause.",
        proposed_change="Update the handling to accept the observed compatible input.",
        technical_justification="The verified root cause explains the failed operation.",
        evidence_ids=tuple(cited),
        preconditions=("Confirm the current behavior and proposed compatibility.",),
        expected_outcome="The operation completes for the observed input.",
        risk_level="unknown",
        impact_summary=("The failed operation can complete again.",),
        confidence="medium",
        uncertainty=("The full consumer set may not be present in the graph.",),
        preview=ChangePreview(
            current_state="Observed operation fails for the cited input.",
            proposed_state="Operation accepts the cited input.",
            reason="The verified cause is addressed.",
            evidence_ids=tuple(cited),
            conceptual_only=True,
        ),
        preferred_rationale="This addresses the verified cause with limited scope.",
    )
    return report, recommendation, evidence_id


def test_grounded_proposal_gets_complete_plan_and_explicit_unknown_rollback():
    report, recommendation, _ = case()

    level, risks, impact, validation, rollback, checks, eligible, reasons = assess_proposal(
        report, recommendation
    )

    assert level == "unknown"
    assert risks and all(risk.severity == "unknown" for risk in risks)
    assert impact.current_confirmed == ("Operation failed",)
    assert validation and validation.before_change and validation.after_change
    assert rollback and rollback.reversibility == "unknown"
    assert "No verified prior healthy state" in rollback.prior_state
    assert all(check.passed for check in checks)
    assert eligible and not reasons


def test_fabricated_evidence_reference_blocks_approval():
    report, recommendation, _ = case(cited=[uuid4()])

    _, _, _, _, _, checks, eligible, reasons = assess_proposal(report, recommendation)

    assert not eligible
    assert any(check.name == "Evidence provenance" and not check.passed for check in checks)
    assert any("citations are missing" in reason for reason in reasons)


def test_unobserved_target_blocks_approval():
    report, recommendation, _ = case(target="invented-resource")

    _, _, _, _, _, checks, eligible, _ = assess_proposal(report, recommendation)

    assert not eligible
    assert any(check.name == "Target resource" and not check.passed for check in checks)


def test_contradictory_root_evidence_requires_additional_review():
    report, recommendation, _ = case(contradictory=[uuid4()])

    _, _, _, _, _, checks, eligible, _ = assess_proposal(report, recommendation)

    assert not eligible
    assert any(check.name == "Contradictory evidence" and not check.passed for check in checks)


def test_dependency_path_is_potential_exposure_not_confirmed_impact():
    report, recommendation, _ = case(domains=("schema_contract",))
    upstream, downstream = uuid4(), uuid4()
    report.dependency_nodes = [
        SimpleNamespace(node_id=upstream, resource_name="service-x"),
        SimpleNamespace(node_id=downstream, resource_name="consumer-y"),
    ]
    report.dependency_edges = [SimpleNamespace(source_node_id=upstream, target_node_id=downstream)]

    _, _, impact, _, _, _, eligible, _ = assess_proposal(report, recommendation)

    assert "consumer-y" not in impact.current_confirmed
    assert impact.potential_downstream == (
        "Dependency-connected downstream resource; impact is not verified: consumer-y",
    )
    assert eligible


def test_unmasked_personal_value_blocks_approval():
    report, recommendation, _ = case()
    recommendation = recommendation.model_copy(
        update={"proposed_change": "Use operator@example.com as the new owner."}
    )

    _, _, _, _, _, checks, eligible, _ = assess_proposal(report, recommendation)

    assert not eligible
    assert any(check.name == "Sensitive information" and not check.passed for check in checks)
