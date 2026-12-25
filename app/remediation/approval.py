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
    elif plan.approval_ready:
        status = "pending_review"
    else:
        status = "insufficient_evidence"
    confidence = diagnosis.root_cause_confidence or diagnosis.confidence
    signal = sanitize_mapping(report.original_signal.model_dump(mode="json"))
    causal_claims = {claim.claim_id: claim for claim in diagnosis.causal_claims}
    chain_claims = tuple(
        causal_claims[claim_id] for claim_id in diagnosis.causal_chain if claim_id in causal_claims
    )
    evidence_labels = {
        str(item.evidence_id): (
            f"Evidence {index:02d}" + (f" · {item.relevance_note}" if item.relevance_note else "")
        )
        for index, item in enumerate(report.evidence_references, start=1)
    }
    missing_information = tuple(
        dict.fromkeys((*report.missing_evidence, *plan.missing_information))
    )
    recommended = plan.recommendation
    risks = tuple(dict.fromkeys(risk.description for risk in plan.risks))
    if report.incident_status == "false_alarm":
        executive_summary = (
            f"{report.original_signal.source} reported {report.original_signal.message} "
            f"for {report.original_signal.resource_id}; the investigation found a false alarm. "
            "No corrective action is recommended. Human review is not required."
        )
    else:
        executive_parts = [
            f"{report.original_signal.source} reported {report.original_signal.message} "
            f"for {report.original_signal.resource_id}.",
            f"Verified root cause: {diagnosis.root_cause_description}"
            if diagnosis.root_cause_description
            else "A root cause was not verified from available evidence.",
        ]
        if recommended:
            executive_parts.append(
                f"Proposed remediation: {recommended.title} for {recommended.target_resource}: "
                f"{recommended.proposed_change}"
            )
            if risks:
                executive_parts.append("Major risks: " + "; ".join(risks[:3]))
            executive_parts.append(
                "Expected impact: " + "; ".join(plan.impact.expected_benefit)
                if plan.impact.expected_benefit
                else "Expected impact has not been established."
            )
            executive_parts.append(
                "Validation: " + "; ".join(plan.validation.success_criteria)
                if plan.validation
                else "A validation plan is not available."
            )
            executive_parts.append(
                "Rollback readiness: "
                + (
                    f"{plan.rollback.reversibility}; {plan.rollback.prior_state}"
                    if plan.rollback
                    else "not established"
                )
            )
        else:
            executive_parts.append(
                "No corrective proposal is ready; additional evidence or prerequisites are needed."
            )
        executive_parts.append(f"Human review status: {status.replace('_', ' ')}.")
        executive_summary = " ".join(executive_parts)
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
        causal_chain=tuple(claim.description for claim in chain_claims),
        causal_claim_ids=tuple(claim.claim_id for claim in chain_claims),
        causal_claim_evidence={
            str(claim.claim_id): tuple(ref.evidence_id for ref in claim.supporting_evidence)
            for claim in chain_claims
        },
        evidence_labels=evidence_labels,
        executive_summary=executive_summary,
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
        missing_information=missing_information,
        affected_resources=tuple(diagnosis.affected_resources),
        plan=plan,
        review_status=status,
        investigation_usage=report.usage_summary.model_dump(mode="json"),
        previous_package_id=previous_package_id,
        material_changes=material_changes,
    )
    usage = package.investigation_usage
    sanitized = sanitize_value(
        package.model_dump(mode="json", exclude={"plan": {"approval_ready"}})
    )
    # These values are counters, not model credentials or token content.
    sanitized["investigation_usage"] = usage
    return ApprovalPackage.model_validate(sanitized)


def package_markdown(package: ApprovalPackage) -> str:
    """Render a sanitized package snapshot without evidence source payloads."""
    p = package
    plan = p.plan

    def evidence_names(ids) -> str:
        labels = tuple(
            dict.fromkeys(p.evidence_labels.get(str(item), "Evidence reference") for item in ids)
        )
        return ", ".join(labels) if labels else "None recorded"

    def utc_stamp(value: datetime) -> str:
        return value.astimezone(UTC).strftime("%Y-%m-%d %H:%M UTC")

    lines = [
        "# NEXUS remediation approval package",
        "",
        f"**Package version:** {p.version}",
        f"**Created:** {utc_stamp(p.created_at)}",
        f"**Review status:** {p.review_status.replace('_', ' ').title()}",
        "**Read-only:** NEXUS is advisory. No operational changes are applied.",
        "",
        "## Executive summary",
        "",
        p.executive_summary or "No executive summary was recorded for this package.",
        "",
        "## Investigation",
        "",
        f"**Signal:** {p.original_signal.source} reported {p.original_signal.message}",
        f"**Signal resource:** {p.original_signal.resource_id}",
        f"**Signal time:** {utc_stamp(p.original_signal.timestamp)}",
        f"**Outcome:** {p.investigation_outcome.replace('_', ' ').title()}",
        f"**Severity:** {p.severity.title()}",
        f"**Failure domains:** "
        f"{', '.join(x.replace('_', ' ').title() for x in p.failure_domains) or 'Not established'}",
        f"**Root cause:** {p.root_cause or 'Not established'}",
        f"**Diagnosis confidence:** {p.diagnosis_confidence.title()}",
        "",
        "## Verified causal chain",
        "",
    ]
    if p.causal_chain:
        for index, description in enumerate(p.causal_chain):
            claim_id = str(p.causal_claim_ids[index]) if index < len(p.causal_claim_ids) else ""
            claim_evidence = p.causal_claim_evidence.get(claim_id, ())
            lines.append(f"{index + 1}. {description} | Evidence: {evidence_names(claim_evidence)}")
    else:
        lines.append("No verified causal chain was established.")
    lines += [
        "",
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
            "**Evidence:** " + evidence_names(r.evidence_ids),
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
                    f"- {utc_stamp(item.decided_at)} - "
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
                    "**Supporting evidence:** " + evidence_names(alternative.evidence_ids),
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
        "**Supporting references:** " + evidence_names(p.supporting_evidence),
        "**Contradictory references:** " + evidence_names(p.contradictory_evidence),
        "**Usage:** "
        + ", ".join(
            f"{key.replace('_', ' ')}: {value}" for key, value in p.investigation_usage.items()
        ),
        "**Approval eligible:** " + ("Yes" if plan.approval_ready else "No"),
    ]
    if p.missing_information:
        lines += ["", "## Missing information", ""] + [
            f"- {item}" for item in p.missing_information
        ]
    if plan.eligibility_reasons:
        lines += ["", "**Reasons approval is withheld:**"] + [
            f"- {reason}" for reason in plan.eligibility_reasons
        ]
    lines += ["", "No operational changes have been applied.", ""]
    return str(sanitize_value("\n".join(lines)))
