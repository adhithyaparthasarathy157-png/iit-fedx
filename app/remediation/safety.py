"""Conservative, evidence-linked risk, impact, validation and rollback planning."""

from __future__ import annotations

from collections import defaultdict, deque

from app.remediation.models import (
    ImpactAssessment,
    Recommendation,
    RiskItem,
    RiskLevel,
    RollbackPlan,
    SafetyCheck,
    ValidationPlan,
)
from app.schemas.enums import VerificationStatus
from app.security.redaction import redact_text
from app.workflow.diagnose import Report


def _evidence_ids(report: Report) -> set:
    return {reference.evidence_id for reference in report.evidence_references}


def _target_resources(report: Report) -> set[str]:
    diagnosis = report.diagnosis
    values = {
        report.original_signal.resource_id,
        diagnosis.originating_resource,
        *diagnosis.affected_resources,
        *(node.resource_name for node in report.dependency_nodes),
    }
    return {
        value.strip().casefold() for value in values if isinstance(value, str) and value.strip()
    }


def _impact(report: Report, recommendation: Recommendation | None) -> ImpactAssessment:
    directly = list(dict.fromkeys(report.diagnosis.affected_resources))
    if (
        report.diagnosis.originating_resource
        and report.diagnosis.originating_resource not in directly
    ):
        directly.insert(0, report.diagnosis.originating_resource)
    node_names = {node.node_id: node.resource_name for node in report.dependency_nodes}
    children: dict[str, list[str]] = defaultdict(list)
    for edge in report.dependency_edges:
        source = node_names.get(edge.source_node_id)
        target = node_names.get(edge.target_node_id)
        if source and target:
            children[source].append(target)

    visited = {name.casefold() for name in directly}
    downstream: list[str] = []
    queue = deque(directly)
    while queue:
        source = queue.popleft()
        for target in children.get(source, ()):
            if target.casefold() not in visited:
                visited.add(target.casefold())
                downstream.append(target)
                queue.append(target)

    current = tuple(
        dict.fromkeys(
            [*report.assessment.observed_impact]
            + [
                f"{impact.resource}: {impact.status}"
                for impact in report.impacts
                if impact.status.casefold() in {"observed", "confirmed", "affected"}
            ]
        )
    )
    negative = tuple(
        f"{risk.severity.title()} risk: {risk.description}"
        for risk in _risk_items(report, recommendation)
    )
    benefit = (recommendation.expected_outcome,) if recommendation else ()
    downstream_notes = tuple(
        f"Dependency-connected downstream resource; impact is not verified: {name}"
        for name in downstream
    )
    return ImpactAssessment(
        current_confirmed=current,
        expected_benefit=benefit,
        potential_negative=negative,
        directly_affected=tuple(directly),
        potential_downstream=downstream_notes,
        requiring_validation=tuple(dict.fromkeys([*directly, *downstream])),
        unknowns=(
            "Business impact and customer counts were not measured by the investigation.",
            "Dependency links identify possible downstream exposure, not confirmed impact.",
        ),
    )


def _risk_items(report: Report, recommendation: Recommendation | None) -> tuple[RiskItem, ...]:
    if recommendation is None:
        return ()
    domain = {str(value) for value in report.failure_domains}
    refs = tuple(recommendation.evidence_ids)
    risks: list[RiskItem] = []
    if domain.intersection({"schema_contract", "sql_transformation", "data_pipeline"}):
        risks.append(
            RiskItem(
                category="backward_incompatibility",
                description=(
                    "A schema or transformation contract change can affect other consumers."
                ),
                applicability="The diagnosis concerns a data contract or transformation.",
                consequence="A downstream consumer may reject the changed output.",
                severity="medium",
                mitigation=(
                    "Validate identified consumers against the proposed contract before rollout; "
                    "use a compatible transition if consumers are not all known."
                ),
                evidence_ids=refs,
                assumption="The retrieved dependency graph may not represent every consumer.",
            )
        )
    if domain.intersection({"authorization", "authentication"}):
        risks.append(
            RiskItem(
                category="security_exposure",
                description=(
                    "An identity or access-control change can widen access if scope is incorrect."
                ),
                applicability="The diagnosis concerns authentication or authorization.",
                consequence=(
                    "Resources or actions beyond the required operation could become accessible."
                ),
                severity="high",
                mitigation=(
                    "Review the exact identity, action and resource scope with the service owner; "
                    "verify denied and permitted cases after the change."
                ),
                evidence_ids=refs,
                assumption="The investigation does not establish the full access-policy boundary.",
            )
        )
    if domain.intersection({"configuration", "infrastructure", "cloud_service", "connectivity"}):
        risks.append(
            RiskItem(
                category="service_interruption",
                description="Changing a live service setting or dependency can interrupt service.",
                applicability=(
                    "The diagnosis concerns runtime configuration, infrastructure or connectivity."
                ),
                consequence="The affected operation or a dependent service may remain unavailable.",
                severity="medium",
                mitigation=(
                    "Confirm active state and maintenance constraints, then validate the operation "
                    "and dependent services in a controlled rollout."
                ),
                evidence_ids=refs,
                assumption="The retrieved evidence does not establish a safe deployment window.",
            )
        )
    if not risks:
        risks.append(
            RiskItem(
                category="recovery_complexity",
                description="The operational effects of this change are not fully established.",
                applicability="The report does not identify a sufficiently detailed risk category.",
                consequence="Unexpected behavior may require more investigation to recover.",
                severity="unknown",
                mitigation="Review the scope and recovery procedure with the responsible engineer.",
                evidence_ids=refs,
                assumption="Available investigation evidence cannot narrow this risk.",
            )
        )
    return tuple(risks)


def _safe_text(recommendation: Recommendation) -> bool:
    values = [
        recommendation.title,
        recommendation.objective,
        recommendation.target_resource,
        recommendation.affected_component,
        recommendation.verified_problem,
        recommendation.proposed_change,
        recommendation.technical_justification,
        recommendation.expected_outcome,
        recommendation.preferred_rationale,
        recommendation.preview.current_state,
        recommendation.preview.proposed_state,
        recommendation.preview.reason,
        *recommendation.preconditions,
        *recommendation.assumptions,
        *recommendation.uncertainty,
        *recommendation.impact_summary,
        *(
            text
            for alternative in recommendation.alternatives
            for text in (
                alternative.title,
                alternative.approach,
                alternative.target_resource,
                alternative.reversibility,
                *alternative.advantages,
                *alternative.disadvantages,
                *alternative.risks,
                *alternative.expected_impact,
                *alternative.preconditions,
            )
        ),
    ]
    return all(redact_text(value) == value for value in values)


def assess_proposal(
    report: Report,
    recommendation: Recommendation | None,
) -> tuple[
    RiskLevel,
    tuple[RiskItem, ...],
    ImpactAssessment,
    ValidationPlan | None,
    RollbackPlan | None,
    tuple[SafetyCheck, ...],
    bool,
    tuple[str, ...],
]:
    """Assess a proposal without claiming operational changes have occurred."""
    risks = _risk_items(report, recommendation)
    impact = _impact(report, recommendation)
    if recommendation is None:
        checks = (
            SafetyCheck(
                name="Investigation identity",
                passed=(report.investigation_id == report.assessment.investigation_id),
                detail="The assessment belongs to this persisted investigation."
                if report.investigation_id == report.assessment.investigation_id
                else "The assessment identity does not match the investigation.",
            ),
        )
        return (
            "unknown",
            risks,
            impact,
            None,
            None,
            checks,
            False,
            ("No recommendation is present, so this plan cannot enter approval review.",),
        )

    known_evidence = _evidence_ids(report)
    cited = set(recommendation.evidence_ids)
    root_claims = [
        claim
        for claim in report.diagnosis.causal_claims
        if claim.role == "originating_root_cause"
        and claim.verification_status is VerificationStatus.VERIFIED
    ]
    root_evidence = {
        reference.evidence_id for claim in root_claims for reference in claim.supporting_evidence
    }
    root_conflicts = {
        reference.evidence_id for claim in root_claims for reference in claim.contradictory_evidence
    }
    known_resources = _target_resources(report)
    target_matches = recommendation.target_resource.casefold() in known_resources
    identity_ok = (
        report.investigation_id == report.assessment.investigation_id
        and report.investigation_id == report.diagnosis.investigation_id
    )
    provenance_ok = bool(cited) and cited <= known_evidence
    root_ok = (
        report.diagnosis.resolution == "supported"
        and report.diagnosis.verification_status is VerificationStatus.VERIFIED
        and bool(root_claims)
        and bool(cited.intersection(root_evidence))
    )
    no_conflict = not root_conflicts and not report.diagnosis.contradictory
    target_ok = bool(
        target_matches
        and recommendation.preview.evidence_ids
        and set(recommendation.preview.evidence_ids) <= known_evidence
    )
    fields_ok = bool(recommendation.preconditions) and bool(recommendation.technical_justification)
    validation = ValidationPlan(
        before_change=(
            "Confirm the target's current state and record a baseline before any change.",
            "Confirm preconditions and identify affected dependencies to protect.",
        ),
        after_change=(
            "Verify the intended condition against the proposed change preview.",
            "Repeat the failed operation and check relevant data integrity.",
            "Check affected and connected resources for compatibility and new errors.",
        ),
        success_criteria=(
            recommendation.expected_outcome,
            "The repeated operation has no original failure and required dependency checks pass.",
        ),
        failure_criteria=(
            "The original failure persists or the intended condition is not observable.",
            "A dependency fails, data integrity is uncertain, or a new material error appears.",
        ),
    )
    prior_operation_observed = any(
        event.resource_id
        and event.resource_id.casefold() == recommendation.target_resource.casefold()
        and event.status.casefold() in {"healthy", "recovered", "available", "succeeded"}
        and event.timestamp < report.original_signal.timestamp
        for event in report.timeline
    )
    rollback = RollbackPlan(
        reversibility="unknown",
        prior_state=(
            "Prior healthy operation observed; exact restoration revision is unknown."
            if prior_operation_observed
            else "No verified prior healthy state or exact restoration version is established."
        ),
        prerequisites=(
            "Identify and preserve the exact prior state using the approved recovery process.",
            "Confirm restoration is compatible with data written after the proposed change.",
        ),
        triggers=(
            "The original failure persists after validation.",
            "Validation finds a new service or data-integrity failure attributable to the change.",
        ),
        restoration=(
            "If prerequisites are met, restore the prior state using the approved procedure.",
        ),
        verification=(
            "Repeat the operation and confirm the restored state and dependencies are healthy.",
        ),
        residual_risk=("Recovery depends on a prior state that must be verified before action."),
        limitations=("No exact snapshot, backup or restoration version was established.",),
    )
    sensitive_ok = _safe_text(recommendation)
    checks = (
        SafetyCheck(
            name="Investigation identity",
            passed=identity_ok,
            detail="Recommendation is bound to a consistent investigation identity."
            if identity_ok
            else "Investigation, assessment and diagnosis identities do not agree.",
        ),
        SafetyCheck(
            name="Evidence provenance",
            passed=provenance_ok,
            detail="Every cited recommendation record exists in this investigation."
            if provenance_ok
            else "One or more recommendation citations are missing from this investigation.",
        ),
        SafetyCheck(
            name="Verified root cause",
            passed=root_ok,
            detail="The proposal cites a verified originating cause."
            if root_ok
            else "A verified originating cause and supporting citation are required.",
        ),
        SafetyCheck(
            name="Target resource",
            passed=target_ok,
            detail="The target and preview link to known investigation resources and evidence."
            if target_ok
            else "The target or preview evidence is not grounded in the investigation.",
        ),
        SafetyCheck(
            name="Contradictory evidence",
            passed=no_conflict,
            detail="Cited evidence does not conflict with the verified root claim."
            if no_conflict
            else "A cited record is marked as contradictory to the verified root claim.",
        ),
        SafetyCheck(
            name="Required planning",
            passed=fields_ok and validation is not None and rollback is not None,
            detail="Preconditions, validation and rollback considerations are present."
            if fields_ok and validation is not None and rollback is not None
            else "Required preconditions, validation or rollback considerations are incomplete.",
        ),
        SafetyCheck(
            name="Sensitive information",
            passed=sensitive_ok,
            detail="Proposal text contains no recognizable unmasked sensitive values."
            if sensitive_ok
            else "Proposal text contains a value that should be masked before review.",
        ),
    )
    failed = tuple(check.detail for check in checks if not check.passed)
    level: RiskLevel = (
        "unknown"
        if any(risk.severity == "unknown" for risk in risks)
        else "high"
        if any(risk.severity in {"high", "critical"} for risk in risks)
        else "medium"
        if risks
        else "unknown"
    )
    return level, risks, impact, validation, rollback, checks, not failed, failed
