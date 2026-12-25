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
        "Repair the evidenced pipeline condition",
        "Repair the pipeline stage or source condition named in the causal finding. Confirm the "
        "failed run and downstream contract before selecting an implementation.",
    ),
    FailureDomain.SCHEMA_CONTRACT: (
        "Restore the evidenced schema contract",
        "Review the observed field or type change against the consumer contract, then restore "
        "compatibility for the evidenced change. Confirm required types and defaults before "
        "editing the schema.",
    ),
    FailureDomain.SQL_TRANSFORMATION: (
        "Repair the evidenced SQL transformation",
        "Update the SQL operation named in the causal finding while preserving observed input "
        "and output requirements. Confirm the intended query behavior before changing it.",
    ),
    FailureDomain.CONFIGURATION: (
        "Resolve the evidenced configuration regression",
        "Compare the setting named in the causal finding with approved configuration history. "
        "Restore or change it only after confirming the active environment and intended value.",
    ),
    FailureDomain.AUTHORIZATION: (
        "Resolve the evidenced authorization mismatch",
        "Review the identity, policy and permission named in the causal finding against an "
        "approved access record. Restore only the verified required scope and preserve least "
        "privilege.",
    ),
    FailureDomain.AUTHENTICATION: (
        "Resolve the evidenced authentication condition",
        "Repair the authentication condition named in the causal finding without exposing or "
        "reusing credential material. Confirm the intended identity flow with its owner.",
    ),
    FailureDomain.CONNECTIVITY: (
        "Repair the evidenced connectivity path",
        "Inspect the path or dependency condition named in the causal finding. Confirm endpoint, "
        "route and dependency state before changing the path, then validate dependent services.",
    ),
    FailureDomain.CLOUD_SERVICE: (
        "Address the evidenced cloud service condition",
        "Use provider and dependent-service observations to address the service condition named "
        "in the causal finding. Confirm recovery before treating the incident as resolved.",
    ),
    FailureDomain.API_DEPENDENCY: (
        "Repair the evidenced API dependency behavior",
        "Review the request or dependency behavior named in the causal finding against the "
        "observed API contract. Validate the caller path and downstream consumers.",
    ),
    FailureDomain.RATE_LIMIT: (
        "Improve the evidenced rate-limit handling",
        "Adjust the caller behavior identified by the causal finding after confirming the active "
        "limit and caller scope. Do not assume that a higher quota is available.",
    ),
    FailureDomain.DATA_QUALITY: (
        "Repair the evidenced data-quality source",
        "Review the producer or transformation behavior named in the causal finding against the "
        "observed failing records. Validate corrected records and downstream use.",
    ),
    FailureDomain.APPLICATION_CODE: (
        "Correct the evidenced application defect",
        "Review the component or deployed change named in the causal finding and update that "
        "behavior only after confirming the intended behavior and compatibility boundaries.",
    ),
    FailureDomain.INFRASTRUCTURE: (
        "Repair the evidenced infrastructure condition",
        "Inspect the resource or infrastructure setting named in the causal finding. Confirm the "
        "desired state and recovery path before changing it, then validate dependent services.",
    ),
    FailureDomain.OTHER: (
        "Address the evidenced originating condition",
        "Use the verified causal finding to identify the component and behavior that need "
        "attention. Confirm a concrete intended state before selecting a change.",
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
            "Address the evidenced originating condition",
            "Use the verified causal finding to identify the component and behavior that need "
            "attention. Confirm a concrete intended state before selecting a change.",
        ),
    )


def _schema_removal(problem: str):
    match = re.search(
        r"^Column (?P<column>.+?) was removed from "
        r"(?P<dataset>[A-Za-z0-9_-]+)\.(?P<table>[A-Za-z0-9_-]+)\b",
        problem,
        re.IGNORECASE,
    )
    return match.groupdict() if match else None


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
                schema_removal = (
                    _schema_removal(problem)
                    if root.failure_domain == FailureDomain.SCHEMA_CONTRACT
                    else None
                )
                target = (
                    root.source_resource
                    or report.diagnosis.originating_resource
                    or report.original_signal.resource_id
                )
                component = root.failure_domain.value.replace("_", " ")
                if root.target_resource and root.target_resource != target:
                    component = f"{component} affecting {root.target_resource}"
                affected = root.target_resource or target
                preview_current = problem
                preview_proposed = None
                objective = f"Address the verified causal condition on {target}."
                if schema_removal:
                    field = schema_removal["column"]
                    table = f"{schema_removal['dataset']}.{schema_removal['table']}"
                    title = f"Reintroduce {field} in {table}"
                    component = f"{table}.{field} schema contract"
                    objective = (
                        f"On {target}, restore {table}.{field} with a "
                        "consumer-compatible definition."
                    )
                    proposal = (
                        f"On {target}, reintroduce column {field} in {table} after confirming "
                        "its type, "
                        "nullability and constraints against the current consumer contract. "
                        "The retrieved evidence does not establish the required definition; "
                        "leave those values unknown until an authorized source confirms them."
                    )
                    preview_current = (
                        f"The latest retrieved schema revision for {table} omits column {field}."
                    )
                    preview_proposed = (
                        f"Column {field} is present in {table} with a consumer-compatible type, "
                        "nullability and constraints confirmed before any change."
                    )
                    justification = (
                        f"The verified cause links removal of {table}.{field} to the consumer "
                        f"error using {len(support_ids)} retrieved records. Evidence does not "
                        "establish the replacement type or constraints, so confirm them before "
                        "a change."
                    )
                else:
                    proposal = (
                        f"On {target}, {action} Verified originating cause: {problem} "
                        f"The finding links this source to {affected}. Confirm the current state "
                        "and required values against an authorized source before any change."
                    )
                    justification = (
                        f"The verified originating claim states: {root.description} "
                        f"It is supported by {len(support_ids)} retrieved record(s). The proposal "
                        "names the source and affected resource but leaves unobserved values and "
                        "permissions unresolved."
                    )
                recommendation = Recommendation(
                    title=title,
                    objective=objective,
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
                        current_state=preview_current,
                        proposed_state=preview_proposed or proposal,
                        reason=(
                            f"This proposal is tied to the verified cause on {target}. "
                            "Implementation values not established by the evidence remain "
                            "unknown and must be confirmed before change."
                        ),
                        evidence_ids=support_ids,
                        conceptual_only=True,
                    ),
                    preferred_rationale=(
                        f"This proposal addresses the verified originating finding on {target} "
                        f"and names {affected} as the linked affected resource. No alternate "
                        "change is proposed because the report does not establish a distinct "
                        "evidence-backed option."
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
    return RemediationPlan.model_validate(
        sanitize_value(result.model_dump(mode="json", exclude={"approval_ready"}))
    )
