"""Validate model proposals and feed only scoped hypotheses/actions to planning."""

import re
from uuid import UUID, uuid5

from app.hypotheses.models import ConfidenceAssessment, Hypothesis
from app.hypotheses.plan import Candidate, InvestigationPlan
from app.hypotheses.planner import build_plan
from app.hypotheses.reasoning import ReasoningContext, ReasoningResponse
from app.schemas.enums import HypothesisStatus
from app.security.redaction import redact_text
from app.tools.gateway import Gateway
from app.workflow.state import InvestigationState


def _hypothesis_from_candidate(candidate: Candidate) -> Hypothesis:
    fields = Hypothesis.model_fields
    return Hypothesis.model_validate(
        {key: value for key, value in candidate.model_dump().items() if key in fields}
    )


def apply_reasoning(
    state: InvestigationState,
    gateway: Gateway,
    plan: InvestigationPlan,
    context: ReasoningContext,
    response: ReasoningResponse,
) -> tuple[InvestigationPlan, tuple]:
    # Providers are a trust boundary, including test doubles and future adapters.
    response = ReasoningResponse.model_validate(response.model_dump(mode="json", warnings=False))
    allowed_actions = {item.action_id for item in context.eligible_actions}
    ranked = list(response.ranked_action_ids)
    if len(ranked) != len(set(ranked)) or not set(ranked) <= allowed_actions:
        raise ValueError("model ranked an unknown action")

    support = set(plan.assessment.references("support"))
    contrary = set(plan.assessment.references("against"))
    contextual = set(plan.assessment.references("context"))
    evidence = {item.evidence_id for item in context.evidence}
    evidence.update(context.omitted_evidence_ids)
    for value in _response_text(response):
        for match in re.finditer(
            r"\b(?:evidence(?:_id)?|citation)(?:\s+id)?\s*[:=]\s*([^\s,;.)]+)",
            value,
            flags=re.IGNORECASE,
        ):
            try:
                cited = UUID(match.group(1).strip("'\"`"))
            except ValueError as exc:
                raise ValueError("model cited an invalid evidence reference") from exc
            if cited not in evidence:
                raise ValueError("model cited evidence outside the retrieved context")
    authorized = gateway.authorized_resources
    operation_names = {item.operation for item in context.eligible_actions}
    current = {item.hypothesis_id: item for item in state.active_hypotheses}
    current.update(
        {item.hypothesis_id: _hypothesis_from_candidate(item) for item in plan.candidates}
    )

    proposals = []
    for proposal in response.proposals:
        if (
            proposal.affected_resource not in authorized
            or proposal.originating_resource not in {None, *authorized}
            or not set(proposal.test_sources) <= operation_names
            or not set(proposal.supporting_evidence_ids) <= support
            or not set(proposal.contradictory_evidence_ids) <= contrary
            or not set(proposal.contextual_evidence_ids) <= contextual
            or not set(proposal.supporting_evidence_ids + proposal.contradictory_evidence_ids)
            <= evidence
        ):
            raise ValueError("model proposed an out-of-scope hypothesis")
        if set(proposal.supporting_evidence_ids) & set(proposal.contradictory_evidence_ids):
            raise ValueError("model assigned evidence both for and against a hypothesis")
        identity = (
            f"{proposal.failure_domain.value}/{proposal.affected_resource}/"
            f"{redact_text(proposal.description).casefold().strip()}"
        )
        hypothesis_id = uuid5(state.investigation_id, "model-hypothesis/" + identity)
        existing = current.get(hypothesis_id)
        support_ids = tuple(
            sorted(
                set(proposal.supporting_evidence_ids)
                | (set(existing.supporting_evidence_ids) if existing else set())
            )
        )
        contrary_ids = tuple(
            sorted(
                set(proposal.contradictory_evidence_ids)
                | (set(existing.contradictory_evidence_ids) if existing else set())
            )
        )
        hypothesis = Hypothesis(
            hypothesis_id=hypothesis_id,
            description=redact_text(proposal.description),
            proposed_failure_domain=proposal.failure_domain,
            supporting_evidence_ids=list(support_ids),
            contradictory_evidence_ids=list(contrary_ids),
            required_additional_evidence=[redact_text(item) for item in proposal.missing_evidence],
            affected_resource=proposal.affected_resource,
            originating_resource=proposal.originating_resource,
            test_sources=proposal.test_sources,
            testable_predictions=tuple(redact_text(item) for item in proposal.testable_predictions),
            contextual_evidence_ids=proposal.contextual_evidence_ids,
            assumptions=existing.assumptions if existing else (),
            status=(HypothesisStatus.INVESTIGATING if support_ids else HypothesisStatus.UNTESTED),
            confidence=ConfidenceAssessment(
                level="low",
                rationale=redact_text(proposal.rationale),
                uncertainty=(
                    "Model proposal; deterministic evidence verification remains required."
                ),
            ),
        )
        proposals.append(hypothesis)

    revisions = []
    for revision in response.revisions:
        old = current.get(revision.hypothesis_id)
        if old is None:
            raise ValueError("model revised an unknown hypothesis")
        if (
            not set(revision.supporting_evidence_ids) <= support
            or not set(revision.contradictory_evidence_ids) <= contrary
            or not set(revision.contextual_evidence_ids) <= evidence
            or set(revision.supporting_evidence_ids) & set(revision.contradictory_evidence_ids)
        ):
            raise ValueError("model revision cites invalid evidence")
        support_ids = sorted(
            set(old.supporting_evidence_ids) | set(revision.supporting_evidence_ids)
        )
        contrary_ids = sorted(
            set(old.contradictory_evidence_ids) | set(revision.contradictory_evidence_ids)
        )
        if revision.status == HypothesisStatus.SUPPORTED and not support_ids:
            raise ValueError("supported hypothesis lacks support")
        if revision.status == HypothesisStatus.REJECTED and not contrary_ids:
            raise ValueError("rejected hypothesis lacks contradiction")
        revisions.append(
            old.model_copy(
                update={
                    "supporting_evidence_ids": support_ids,
                    "contradictory_evidence_ids": contrary_ids,
                    "contextual_evidence_ids": tuple(
                        sorted(
                            set(old.contextual_evidence_ids) | set(revision.contextual_evidence_ids)
                        )
                    ),
                    "status": revision.status,
                    "confidence": ConfidenceAssessment(
                        level="low",
                        rationale=redact_text(revision.rationale),
                        uncertainty="Model revision is provisional and not causal verification.",
                    ),
                }
            )
        )

    merged = {item.hypothesis_id: item for item in state.active_hypotheses}
    merged.update({item.hypothesis_id: item for item in proposals})
    merged.update({item.hypothesis_id: item for item in revisions})
    prior_hypotheses = state.active_hypotheses
    state.active_hypotheses = sorted(merged.values(), key=lambda item: str(item.hypothesis_id))
    try:
        updated = build_plan(state, gateway._store, gateway, plan.policy)
    except Exception:
        state.active_hypotheses = prior_hypotheses
        raise
    order = {action_id: position for position, action_id in enumerate(ranked)}
    actions = sorted(
        updated.actions,
        key=lambda action: (order.get(action.action_id, len(order)), action.action_id),
    )
    updated = updated.model_copy(update={"actions": tuple(actions)})
    return updated, tuple(ranked)


def _response_text(response: ReasoningResponse) -> tuple[str, ...]:
    values = [response.decision_summary, response.uncertainty]
    for proposal in response.proposals:
        values.extend(
            (
                proposal.description,
                proposal.rationale,
                *proposal.testable_predictions,
                *proposal.missing_evidence,
            )
        )
    for revision in response.revisions:
        values.append(revision.rationale)
    return tuple(values)
