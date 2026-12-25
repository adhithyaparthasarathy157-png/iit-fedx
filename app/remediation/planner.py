"""Build conservative remediation plans from persisted investigation reports."""

from __future__ import annotations

import re
from hashlib import sha256

from app.remediation.models import (
    ChangePreview,
    Recommendation,
    RemediationPlan,
)
from app.schemas.enums import FailureDomain, IncidentStatus, VerificationStatus
from app.security.redaction import sanitize_value
from app.workflow.diagnose import Report

_STRATEGIES: dict[FailureDomain, tuple[str, str]] = {
    FailureDomain.DATA_PIPELINE: (
        "Restore the verified pipeline contract",
        "Correct the verified upstream pipeline condition and validate its downstream consumers.",
    ),
    FailureDomain.SCHEMA_CONTRACT: (
        "Restore schema compatibility",
        "Align the verified producer and consumer schema contract using retrieved field and type "
        "evidence. "
        "Do not introduce unobserved definitions.",
    ),
    FailureDomain.SQL_TRANSFORMATION: (
        "Correct the verified SQL transformation",
        "Update the transformation implicated by the verified root cause. Validate its output "
        "against "
        "the observed input contract and downstream consumers.",
    ),
    FailureDomain.CONFIGURATION: (
        "Correct the verified configuration regression",
        "Correct only the configuration behavior identified by the verified causal evidence. "
        "Confirm "
        "the active environment and revision before changing it.",
    ),
    FailureDomain.AUTHORIZATION: (
        "Correct the verified permission mismatch",
        "Adjust only the permission or scope established by evidence. Preserve least privilege and "
        "verify the affected operation without broadening unrelated access.",
    ),
    FailureDomain.AUTHENTICATION: (
        "Correct the verified authentication condition",
        "Address the verified authentication mechanism without exposing credential material. "
        "Validate "
        "the affected identity flow without exposing secrets.",
    ),
    FailureDomain.CONNECTIVITY: (
        "Correct the verified connectivity condition",
        "Correct the evidenced connectivity boundary or dependency condition. Validate the "
        "affected "
        "path and dependent services.",
    ),
    FailureDomain.CLOUD_SERVICE: (
        "Address the verified dependency outage",
        "Change only the verified dependency condition. Confirm recovery and validate downstream "
        "behavior before considering the incident resolved.",
    ),
    FailureDomain.API_DEPENDENCY: (
        "Address the verified API dependency condition",
        "Correct the evidenced API dependency behavior. Verify the dependent request path and "
        "downstream consumers.",
    ),
    FailureDomain.RATE_LIMIT: (
        "Correct the verified rate-limit handling",
        "Change evidenced request handling only after confirming the active limit and caller "
        "scope. "
        "Do not assume a higher quota is available.",
    ),
    FailureDomain.DATA_QUALITY: (
        "Correct the verified data-quality condition",
        "Correct the verified producer or transformation behavior behind the violation. Validate "
        "affected records and downstream use.",
    ),
    FailureDomain.APPLICATION_CODE: (
        "Correct the verified application defect",
        "Change the application behavior established by the verified causal evidence. Validate the "
        "affected operation and compatibility boundaries.",
    ),
    FailureDomain.INFRASTRUCTURE: (
        "Correct the verified infrastructure condition",
        "Address only the infrastructure condition established by root-cause evidence. Validate "
        "dependent services and recovery behavior.",
    ),
    FailureDomain.OTHER: (
        "Correct the verified originating condition",
        "Address the originating condition described by verified causal evidence. Validate the "
        "affected operation and dependencies.",
    ),
}


def _verified_root(report: Report):
    diagnosis = report.diagnosis
    if diagnosis.verification_status != VerificationStatus.VERIFIED:
        return None
    if diagnosis.resolution != "supported" or not diagnosis.root_cause_description:
        return None
    chained = set(diagnosis.causal_chain)
    return next(
        (
            claim
            for claim in diagnosis.causal_claims
            if claim.role == "originating_root_cause"
            and claim.verification_status == VerificationStatus.VERIFIED
            and claim.claim_id in chained
            and claim.supporting_evidence
        ),
        None,
    )


def _confidence(report: Report) -> str:
    assessment = report.diagnosis.root_cause_confidence or report.diagnosis.confidence
    level = getattr(assessment.level, "value", assessment.level)
    if level in {"high", "medium"}:
        return level
    return "low"


def _strategy(domain: FailureDomain) -> tuple[str, str]:
    return _STRATEGIES.get(
        domain,
        (
            "Address the verified originating condition",
            "Address the exact mechanism in the verified root-cause finding. Keep the proposal "
            "limited to the affected component and validate dependencies.",
        ),
    )


def _recovery_evidence(report: Report) -> tuple:
    """Find explicit post-signal healthy outcomes on the affected resource only."""
    affected = {
        report.original_signal.resource_id.casefold(),
        *(value.casefold() for value in report.diagnosis.affected_resources),
    }
    if report.diagnosis.originating_resource:
        affected.add(report.diagnosis.originating_resource.casefold())
    recovery = re.compile(
        r"\b(?:recovered?|recovery|restored|healthy|available|succeeded|success)\b",
        re.IGNORECASE,
    )
    return tuple(
        dict.fromkeys(
            reference.evidence_id
            for event in report.timeline
            if event.clock == "event"
            and event.status == "observed"
            and event.timestamp > report.original_signal.timestamp
            and event.resource_id
            and event.resource_id.casefold() in affected
            and recovery.search(event.description)
            for reference in event.evidence_references
        )
    )


def plan_remediation(report: Report) -> RemediationPlan:
    """Create an evidence-grounded plan; this function never applies changes."""
    from app.remediation.safety import assess_proposal

    digest = sha256(report.model_dump_json().encode("utf-8")).hexdigest()
    evidence_ids = {item.evidence_id for item in report.evidence_references}
    impacts = report.assessment.observed_impact
    direct_resources = tuple(dict.fromkeys(report.diagnosis.affected_resources))
    eligibility_evidence: tuple = ()
    incident_impact = tuple(
        dict.fromkeys((*impacts, *(f"Affected resource: {r}" for r in direct_resources)))
    )

    if report.incident_status == IncidentStatus.FALSE_ALARM:
        eligibility_evidence = tuple(ref.evidence_id for ref in report.diagnosis.contradictory)
        eligibility = "no_action_required"
        reason = (
            "No corrective action required. The investigation classified the signal as a false "
            "alarm from the available counterevidence."
        )
        missing = tuple(report.missing_evidence)
        checks = (
            "Retain the cited healthy observations and monitor for a new signal with independent "
            "support.",
        )
        recommendation = None
    elif report.completion_status != "complete":
        eligibility_evidence = tuple(
            ref.evidence_id
            for ref in (*report.diagnosis.supporting_evidence, *report.diagnosis.contradictory)
        )
        eligibility = "incomplete"
        reason = (
            "The investigation did not complete, so its findings are retained but cannot support "
            "a corrective change."
        )
        missing = tuple(
            dict.fromkeys(
                (
                    *report.missing_evidence,
                    "Complete the bounded investigation and resolve its reported limitations.",
                )
            )
        )
        checks = tuple(
            dict.fromkeys(
                (
                    *report.next_checks,
                    "Collect the missing evidence identified by the investigation.",
                )
            )
        )
        recommendation = None
    else:
        root = _verified_root(report)
        if root is None:
            recovered = _recovery_evidence(report)
            eligibility_evidence = recovered or tuple(
                ref.evidence_id
                for ref in (*report.diagnosis.supporting_evidence, *report.diagnosis.contradictory)
            )
            if report.incident_status == IncidentStatus.CONFIRMED and recovered:
                eligibility = "monitoring_sufficient"
                reason = (
                    "A later healthy outcome is present for the affected resource, but no "
                    "verified initiating cause supports a preventive change. Monitoring and "
                    "review are sufficient until evidence establishes a specific cause."
                )
                missing = tuple(
                    dict.fromkeys(
                        (
                            *report.missing_evidence,
                            *report.diagnosis.missing_evidence,
                            "The initiating cause remains unverified; do not infer a preventive "
                            "change.",
                        )
                    )
                )
                checks = (
                    "Monitor the affected resource for recurrence. Reopen the investigation if "
                    "a new failure is observed.",
                )
            else:
                eligibility = "withheld"
                reason = (
                    "A corrective recommendation is withheld because the investigation does not "
                    "establish a verified originating cause."
                )
                missing = tuple(
                    dict.fromkeys((*report.missing_evidence, *report.diagnosis.missing_evidence))
                )
                checks = tuple(
                    dict.fromkeys(
                        (
                            *report.next_checks,
                            "Collect evidence that distinguishes the unresolved causal "
                            "alternatives.",
                        )
                    )
                )
            recommendation = None
        else:
            domain = root.failure_domain
            title, action = _strategy(domain)
            support_ids = tuple(dict.fromkeys(ref.evidence_id for ref in root.supporting_evidence))
            # The report validator ordinarily enforces this too; retain the safety gate here.
            if not support_ids or not set(support_ids) <= evidence_ids:
                eligibility = "withheld"
                reason = (
                    "A corrective recommendation is withheld because the root-cause evidence "
                    "reference is not present in this investigation report."
                )
                missing = ("Restore valid provenance for the verified root-cause evidence.",)
                checks = (
                    "Review the persisted evidence record and report linkage before proposing a "
                    "change.",
                )
                recommendation = None
            else:
                eligibility = "eligible"
                eligibility_evidence = support_ids
                reason = (
                    "A specific corrective proposal is supported by the verified originating "
                    "cause and its retrieved evidence."
                )
                problem = report.diagnosis.root_cause_description
                target = (
                    root.source_resource
                    or report.diagnosis.originating_resource
                    or report.original_signal.resource_id
                )
                component = root.failure_domain.value.replace("_", " ")
                if root.target_resource and root.target_resource != target:
                    component = f"{component} affecting {root.target_resource}"
                proposal = (
                    f"{action} Verified root cause: {problem} "
                    "This is a human-reviewed proposal only; implementation details must be "
                    "confirmed against current state."
                )
                justification = (
                    f"The diagnosis marks this originating cause as verified and cites "
                    f"{len(support_ids)} retrieved record(s). "
                    "The proposal is limited to the verified cause; it does not infer "
                    "undocumented values or permissions."
                )
                recommendation = Recommendation(
                    title=title,
                    objective=f"Correct the verified issue affecting {target}.",
                    target_resource=target,
                    affected_component=component,
                    verified_problem=problem,
                    proposed_change=proposal,
                    technical_justification=justification,
                    evidence_ids=support_ids,
                    preconditions=(
                        "Confirm the affected component and current state against an authorized "
                        "source.",
                        "Confirm all dependencies and obtain the required human change approval.",
                    ),
                    assumptions=(
                        "The verified causal finding still describes the active condition at "
                        "implementation time.",
                    ),
                    expected_outcome=(
                        "The verified failure mechanism no longer occurs and the affected "
                        "operation completes as intended."
                    ),
                    risk_level="unknown",
                    impact_summary=incident_impact
                    or ("The investigation did not quantify business impact.",),
                    confidence=_confidence(report),
                    uncertainty=tuple(
                        dict.fromkeys((*report.diagnosis.missing_evidence, *report.limitations))
                    ),
                    preview=ChangePreview(
                        current_state=problem,
                        proposed_state=proposal,
                        reason=(
                            "Only the verified causal mechanism is used; exact implementation "
                            "values are not inferred."
                        ),
                        evidence_ids=support_ids,
                        conceptual_only=True,
                    ),
                    preferred_rationale=(
                        "This proposal follows the verified root cause and limits scope to its "
                        "target without inventing implementation values. No alternative is offered "
                        "because evidence does not support a distinct approach."
                    ),
                )
                missing = tuple(report.missing_evidence)
                checks = tuple(report.next_checks)

    risk_level, risks, impact, validation, rollback, safety_checks, approval_eligible, reasons = (
        assess_proposal(report, recommendation)
    )
    if recommendation is not None:
        # Risk and impact are generated by the shared safety assessment, not guessed by the planner.
        recommendation = recommendation.model_copy(
            update={
                "risk_level": risk_level,
                "impact_summary": tuple(
                    dict.fromkeys(
                        (
                            *impact.current_confirmed,
                            *impact.expected_benefit,
                            *impact.potential_negative,
                        )
                    )
                )
                or ("No change impact could be established from available evidence.",),
            }
        )
    if recommendation is None and eligibility == "no_action_required":
        approval_eligible = False
    elif recommendation is None:
        approval_eligible = False

    result = RemediationPlan(
        investigation_id=report.investigation_id,
        investigation_digest=digest,
        eligibility=eligibility,
        reason=reason,
        eligibility_evidence=eligibility_evidence,
        missing_information=missing,
        additional_checks=checks,
        recommendation=recommendation,
        risk_level=risk_level,
        risks=risks,
        impact=impact,
        validation=validation,
        rollback=rollback,
        safety_checks=safety_checks,
        approval_eligible=approval_eligible,
        eligibility_reasons=reasons,
    )
    return RemediationPlan.model_validate(sanitize_value(result.model_dump(mode="json")))
