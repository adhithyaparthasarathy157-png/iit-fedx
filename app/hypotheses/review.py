"""Optional single advisory review. No retrieved text, new hypotheses or tool arguments."""

import asyncio
import json
from typing import Literal
from uuid import UUID

from pydantic import Field

from app.evidence.store import SQLiteStore
from app.providers.base import LLMProvider, ProviderResponse, StructuredOutputRequest
from app.schemas.base import StrictModel
from app.workflow.state import InvestigationState


class Review(StrictModel):
    hypothesis_id: UUID
    support: tuple[UUID, ...] = Field(min_length=1, max_length=256)
    against: tuple[UUID, ...] = Field(max_length=256)
    focus: Literal["contradiction", "corroboration"]


async def review(
    plan_id: UUID, store: SQLiteStore, state: InvestigationState, provider: LLMProvider | None
) -> Review | None:
    """Use only with an injected cooperative provider. None keeps the offline ordering."""
    plan = store.get_plan(state.investigation_id, plan_id)
    if plan is None or not plan.references() <= {r.evidence_id for r in state.evidence_references}:
        raise ValueError("wrong review context")
    usage, budget = state.usage, state.budget
    if (
        provider is None
        or not plan.actions
        or state.termination_reason
        or usage.model_calls >= budget.max_model_calls
        or usage.token_usage >= budget.max_token_usage
    ):
        return None
    data = [
        dict(
            hypothesis_id=str(h.hypothesis_id),
            domain=h.proposed_failure_domain,
            support=h.supporting_evidence_ids,
            against=h.contradictory_evidence_ids,
        )
        for h in plan.candidates
    ]
    prompt = json.dumps(data, default=str)
    if len(prompt) > 50000:
        return None
    request = StructuredOutputRequest(
        system_instruction=(
            "Select one candidate for review. Preserve all its support and against IDs in order. "
            "Focus on contradiction if opposed, otherwise corroboration."
        ),
        user_prompt=prompt,
        timeout_seconds=1,
        seed=0,
    )
    usage.model_calls += 1
    try:
        async with asyncio.timeout(1):
            result = await provider.generate_structured(request, Review)
        response = ProviderResponse[Review].model_validate(result.model_dump())
        counts = response.usage
        if counts.input_tokens is None or counts.output_tokens is None:
            usage.token_usage = budget.max_token_usage
            return None
        total = usage.token_usage + counts.input_tokens + counts.output_tokens
        usage.token_usage = min(total, budget.max_token_usage)
        if total > budget.max_token_usage:
            return None
        choice = response.output
        for h in plan.candidates:
            if (
                choice.hypothesis_id == h.hypothesis_id
                and choice.support == tuple(h.supporting_evidence_ids)
                and choice.against == tuple(h.contradictory_evidence_ids)
                and choice.focus == ("contradiction" if choice.against else "corroboration")
            ):
                return choice
    except Exception:
        # Unknown provider cost. Fail closed without exposing provider errors.
        usage.token_usage = budget.max_token_usage
    return None
