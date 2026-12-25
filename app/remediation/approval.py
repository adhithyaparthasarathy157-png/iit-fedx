"""Approval package construction and safe, human-readable exports."""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime
from uuid import UUID, uuid4

from app.remediation.models import ApprovalPackage, RemediationPlan
from app.security.redaction import sanitize_mapping, sanitize_value
from app.workflow.diagnose import Report


def build_package(
    report: Report,
    plan: RemediationPlan,
    *,
    version: int,
    previous_package_id: UUID | None = None,
    material_changes: tuple[str, ...] = (),
) -> ApprovalPackage:
    if report.investigation_id != plan.investigation_id:
        raise ValueError("plan does not belong to the investigation")
    serialized = report.model_dump_json().encode("utf-8")
    digest = hashlib.sha256(serialized).hexdigest()
    if plan.investigation_digest != digest:
        raise ValueError("remediation plan was not derived from this report snapshot")
    evidence = {item.evidence_id for item in report.evidence_references}
    cited = set()
    if plan.recommendation:
        cited.update(plan.recommendation.evidence_ids)
        cited.update(plan.recommendation.preview.evidence_ids)
        for alternative in plan.recommendation.alternatives:
            cited.update(alternative.evidence_ids)
    cited.update(plan.eligibility_evidence)
    for risk in plan.risks:
        cited.update(risk.evidence_ids)
    if not cited <= evidence:
        raise ValueError("remediation plan contains undeclared evidence references")
    diagnosis = report.diagnosis
    if plan.eligibility == "no_action_required":
        status = "no_action_required"
    elif plan.eligibility == "eligible" and plan.approval_eligible:
        status = "pending_review"
    else:
        status = "insufficient_evidence"
    confidence = diagnosis.root_cause_confidence or diagnosis.confidence
    signal = sanitize_mapping(report.original_signal.model_dump(mode="json"))
    package = ApprovalPackage(
        package_id=uuid4(),
        investigation_id=report.investigation_id,
        investigation_version=digest,
        version=version,
        created_at=datetime.now(UTC),
        original_signal=signal,
        investigation_outcome=str(report.incident_status),
        severity=str(report.severity),
        failure_domains=tuple(str(domain) for domain in report.failure_domains),
        root_cause=diagnosis.root_cause_description,
        causal_chain=tuple(str(item) for item in diagnosis.causal_chain),
        diagnosis_confidence=str(confidence.level),
        supporting_evidence=tuple(
            dict.fromkeys(
                (
                    *(item.evidence_id for item in diagnosis.supporting_evidence),
                    *plan.eligibility_evidence,
                )
            )
        ),
        contradictory_evidence=tuple(item.evidence_id for item in diagnosis.contradictory),
        missing_information=tuple(report.missing_evidence) + tuple(plan.missing_information),
        affected_resources=tuple(diagnosis.affected_resources),
        plan=plan,
        review_status=status,
        investigation_usage=report.usage_summary.model_dump(mode="json"),
        previous_package_id=previous_package_id,
        material_changes=material_changes,
    )
    usage = package.investigation_usage
    sanitized = sanitize_value(package.model_dump(mode="json"))
    # These values are counters, not model credentials or token content.
    sanitized["investigation_usage"] = usage
    return ApprovalPackage.model_validate(sanitized)


def package_markdown(package: ApprovalPackage) -> str:
    """Render a sanitized package snapshot without evidence source payloads."""
    p = package
    plan = p.plan
    lines = [
        "# NEXUS remediation approval package",
        "",
        f"**Package version:** {p.version}",
        f"**Created:** {p.created_at.isoformat(timespec='minutes')}",
        f"**Review status:** {p.review_status.replace('_', ' ').title()}",
        "**Read-only:** NEXUS is advisory. No operational changes are applied.",
        "",
        "## Investigation",
        "",
        f"**Signal:** {p.original_signal.source} reported {p.original_signal.message}",
        f"**Signal resource:** {p.original_signal.resource_id}",
        f"**Signal time:** {p.original_signal.timestamp.isoformat(timespec='minutes')}",
        f"**Outcome:** {p.investigation_outcome.replace('_', ' ').title()}",
        f"**Severity:** {p.severity.title()}",
        f"**Failure domains:** "
        f"{', '.join(x.replace('_', ' ').title() for x in p.failure_domains) or 'Not established'}",
        f"**Root cause:** {p.root_cause or 'Not established'}",
        f"**Diagnosis confidence:** {p.diagnosis_confidence.title()}",
        "**Causal chain:** " + (" → ".join(p.causal_chain) or "Not established"),
        "**Affected resources:** " + ("; ".join(p.affected_resources) or "Not established"),
        "",
        "## Recommendation eligibility",
        "",
        f"**Status:** {plan.eligibility.replace('_', ' ').title()}",
        plan.reason,
    ]
    if plan.recommendation:
        r = plan.recommendation
        lines += [
            "",
            "## Recommended change",
            "",
            f"### {r.title}",
            f"**Objective:** {r.objective}",
            f"**Target:** {r.target_resource}",
            f"**Component:** {r.affected_component}",
            f"**Verified problem:** {r.verified_problem}",
            f"**Proposed change:** {r.proposed_change}",
            f"**Technical justification:** {r.technical_justification}",
            f"**Expected outcome:** {r.expected_outcome}",
            f"**Confidence:** {r.confidence.title()}",
            "**Evidence:** " + (", ".join(str(i) for i in r.evidence_ids) or "None"),
            "",
            "## Change preview",
            "",
            f"**Current state:** {r.preview.current_state}",
            f"**Proposed state:** {r.preview.proposed_state}",
            f"**Reason:** {r.preview.reason}",
            "",
            "## Risk assessment",
            "",
            f"**Overall risk:** {plan.risk_level.title()}",
        ]
        for risk in plan.risks:
            lines += [
                f"- **{risk.severity.title()} — {risk.category.replace('_', ' ')}:** "
                f"{risk.description} Why: {risk.applicability} "
                f"Consequence: {risk.consequence} Mitigation: {risk.mitigation}"
            ]
        lines += ["", "## Impact", ""]
        for title, values in (
            ("Current confirmed impact", plan.impact.current_confirmed),
            ("Expected benefit", plan.impact.expected_benefit),
            ("Potential negative impact", plan.impact.potential_negative),
            ("Directly affected resources", plan.impact.directly_affected),
            ("Potential downstream resources", plan.impact.potential_downstream),
            ("Unknown impact", plan.impact.unknowns),
        ):
            lines += [f"**{title}:** " + ("; ".join(values) if values else "None established")]
        if plan.validation:
            lines += ["", "## Validation plan", ""]
            for title, values in (
                ("Before change", plan.validation.before_change),
                ("After change", plan.validation.after_change),
                ("Success criteria", plan.validation.success_criteria),
                ("Failure criteria", plan.validation.failure_criteria),
            ):
                lines += [f"**{title}:**"] + [f"- {item}" for item in values]
        if plan.rollback:
            lines += [
                "",
                "## Rollback considerations",
                "",
                f"**Reversibility:** {plan.rollback.reversibility.title()}",
                f"**Prior state:** {plan.rollback.prior_state}",
            ]
            for title, values in (
                ("Prerequisites", plan.rollback.prerequisites),
                ("Triggers", plan.rollback.triggers),
                ("Proposed restoration", plan.rollback.restoration),
                ("Post-rollback verification", plan.rollback.verification),
            ):
                lines += [f"**{title}:**"] + [f"- {item}" for item in values]
            lines += [f"**Residual risk:** {plan.rollback.residual_risk}"]
        if p.decision_history:
            lines += ["", "## Decision history", ""]
            for item in p.decision_history:
                lines.append(
                    f"- {item.decided_at.isoformat(timespec='minutes')} — "
                    f"{item.action.replace('_', ' ').title()} "
                    f"({item.reviewer or 'Reviewer not recorded'}): "
                    f"{item.comments or 'No comment'}"
                )
    if plan.recommendation:
        r = plan.recommendation
        lines += ["", "## Preconditions and uncertainty", ""]
        for title, values in (
            ("Preconditions", r.preconditions),
            ("Assumptions", r.assumptions),
            ("Remaining uncertainty", r.uncertainty),
        ):
            lines += [f"**{title}:**"] + (
                [f"- {item}" for item in values] if values else ["- None recorded"]
            )
        if r.alternatives:
            lines += ["", "## Alternatives", ""]
            for alternative in r.alternatives:
                lines += [
                    f"### {alternative.title}",
                    f"**Approach:** {alternative.approach}",
                    f"**Target:** {alternative.target_resource}",
                    f"**Reversibility:** {alternative.reversibility}",
                    "**Advantages:** " + ("; ".join(alternative.advantages) or "Not established"),
                    "**Disadvantages:** "
                    + ("; ".join(alternative.disadvantages) or "Not established"),
                    "**Risks:** " + ("; ".join(alternative.risks) or "Not established"),
                    "**Supporting evidence:** "
                    + (", ".join(map(str, alternative.evidence_ids)) or "None"),
                ]
    lines += ["", "## Safety review", ""]
    for check in plan.safety_checks:
        lines.append(
            f"- {'Passed' if check.passed else 'Requires attention'} — {check.name}: {check.detail}"
        )
    lines += [
        "",
        "## Investigation evidence and usage",
        "",
        "**Supporting references:** " + (", ".join(map(str, p.supporting_evidence)) or "None"),
        "**Contradictory references:** "
        + (", ".join(map(str, p.contradictory_evidence)) or "None"),
        "**Missing information:** " + ("; ".join(p.missing_information) or "None recorded"),
        "**Usage:** "
        + ", ".join(
            f"{key.replace('_', ' ')}: {value}" for key, value in p.investigation_usage.items()
        ),
        "**Approval eligible:** " + ("Yes" if plan.approval_eligible else "No"),
    ]
    if plan.eligibility_reasons:
        lines += ["", "**Reasons approval is withheld:**"] + [
            f"- {reason}" for reason in plan.eligibility_reasons
        ]
    lines += ["", "No operational changes have been applied.", ""]
    return str(sanitize_value("\n".join(lines)))
