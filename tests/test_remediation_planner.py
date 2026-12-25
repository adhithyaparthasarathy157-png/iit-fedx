from datetime import timedelta

import pytest

from app.config import Settings
from app.demo_level1 import run_demo
from app.remediation.planner import plan_remediation
from app.schemas.enums import VerificationStatus


def report(case):
    return run_demo(case, Settings(_env_file=None))


def test_verified_schema_cause_generates_grounded_proposal():
    result = report("schema")

    plan = plan_remediation(result)

    assert plan.eligibility == "eligible"
    assert plan.recommendation is not None
    assert plan.recommendation.evidence_ids
    assert set(plan.recommendation.evidence_ids) <= {
        ref.evidence_id for ref in result.evidence_references
    }
    assert plan.recommendation.target_resource in {
        result.original_signal.resource_id,
        result.diagnosis.originating_resource,
        *result.diagnosis.affected_resources,
    }
    assert plan.recommendation.preview.conceptual_only
    assert plan.risk_level != "unknown"
    assert plan.validation is not None
    assert plan.rollback is not None
    assert plan.approval_eligible


def test_false_alarm_requires_no_corrective_action():
    plan = plan_remediation(report("false-alarm"))

    assert plan.eligibility == "no_action_required"
    assert plan.recommendation is None
    assert "No corrective action required." in plan.reason
    assert not plan.approval_eligible


def test_unresolved_cause_withholds_corrective_proposal():
    plan = plan_remediation(report("insufficient"))

    assert plan.eligibility == "withheld"
    assert plan.recommendation is None
    assert plan.missing_information
    assert plan.additional_checks
    assert not plan.approval_eligible


def test_partial_investigation_preserves_findings_but_withholds_changes():
    incomplete = report("schema").model_copy(update={"completion_status": "partial"})

    plan = plan_remediation(incomplete)

    assert plan.eligibility == "incomplete"
    assert plan.recommendation is None
    assert plan.missing_information
    assert plan.safety_checks
    assert not plan.approval_eligible


def test_sensitive_diagnosis_text_is_masked_and_not_approval_eligible():
    original = report("schema")
    diagnosis = original.diagnosis.model_copy(
        update={"root_cause_description": "Owner operator@example.com changed the schema."}
    )
    exposed = original.model_copy(update={"diagnosis": diagnosis})

    plan = plan_remediation(exposed)

    assert plan.recommendation is not None
    assert "operator@example.com" not in plan.recommendation.verified_problem
    assert not plan.approval_eligible
    assert any(not check.passed for check in plan.safety_checks)


def test_recovered_incident_with_unresolved_cause_is_monitoring_only():
    original = report("schema")
    reference = original.evidence_references[0]
    diagnosis = original.diagnosis.model_copy(
        update={
            "resolution": "inconclusive",
            "verification_status": VerificationStatus.INCONCLUSIVE,
            "root_cause_description": None,
            "originating_resource": None,
            "causal_chain": [],
        }
    )
    recovery = original.timeline[-1].model_copy(
        update={
            "timestamp": original.original_signal.timestamp + timedelta(minutes=1),
            "resource_id": original.original_signal.resource_id,
            "description": "Service recovered and is healthy.",
            "status": "observed",
            "clock": "event",
            "evidence_references": [reference],
        }
    )
    recovered = original.model_copy(
        update={"diagnosis": diagnosis, "timeline": [*original.timeline, recovery]}
    )

    plan = plan_remediation(recovered)

    assert plan.eligibility == "monitoring_sufficient"
    assert plan.recommendation is None
    assert plan.eligibility_evidence == (reference.evidence_id,)
    assert plan.additional_checks
    assert not plan.approval_eligible


def test_recommendation_changes_with_verified_failure_class():
    schema = plan_remediation(report("schema"))
    permission = plan_remediation(report("permission"))

    assert schema.recommendation is not None
    assert permission.recommendation is not None
    assert schema.recommendation.title != permission.recommendation.title
    assert schema.recommendation.target_resource != permission.recommendation.target_resource


@pytest.mark.parametrize("case", ["schema", "permission", "upstream", "deployment"])
def test_recommendation_names_the_verified_cause_and_target(case):
    investigation = report(case)
    plan = plan_remediation(investigation)

    assert plan.recommendation is not None
    recommendation = plan.recommendation
    assert recommendation.verified_problem == investigation.diagnosis.root_cause_description
    if case == "schema":
        assert "landing.shipments" in recommendation.proposed_change
        assert "column zone" in recommendation.proposed_change
        assert "unknown" in recommendation.proposed_change
    else:
        assert investigation.diagnosis.root_cause_description in recommendation.proposed_change
    assert recommendation.target_resource in recommendation.proposed_change
    assert recommendation.target_resource in recommendation.objective
    assert recommendation.target_resource in recommendation.preview.reason
    assert "Correct the verified issue" not in recommendation.objective
    assert "Correct the verified issue" not in recommendation.proposed_change


def test_configuration_and_deployment_regressions_get_class_specific_proposals():
    configuration = plan_remediation(report("upstream"))
    deployment = plan_remediation(report("deployment"))

    assert configuration.recommendation is not None
    assert "configuration" in configuration.recommendation.title
    assert configuration.rollback is not None
    assert deployment.recommendation is not None
    assert "application defect" in deployment.recommendation.title
    assert deployment.rollback is not None
