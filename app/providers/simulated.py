"""Deterministic simulated provider for exercising the production reasoning path."""

from __future__ import annotations

import json

from app.hypotheses.reasoning import HypothesisProposal, ReasoningContext, ReasoningResponse
from app.providers.base import (
    OutputModel,
    ProviderResponse,
    ProviderUsage,
    StructuredOutputRequest,
)
from app.schemas.enums import FailureDomain


class SimulatedReasoningProvider:
    """A local deterministic policy. It is simulated and makes no model claim."""

    model_id = "simulated-action-policy-v1"

    async def generate_structured(
        self,
        request: StructuredOutputRequest,
        output_model: type[OutputModel],
    ) -> ProviderResponse[OutputModel]:
        if output_model is not ReasoningResponse:
            raise ValueError("simulated provider only serves the reasoning contract")
        context = ReasoningContext.model_validate_json(request.user_prompt)
        options = list(context.eligible_actions)
        evidence_text = " ".join(row.content.casefold() for row in context.evidence)
        operation_terms = {
            "pipelines": "pipeline",
            "logs": "log",
            "metrics": "metric",
            "dependencies": "dependenc",
            "configuration": "config",
        }
        # The simulation is intentionally transparent: use supplied action
        # context and stable identifiers, without inventing facts.
        ranked = sorted(
            options,
            key=lambda action: (
                not action.dependency_evidence_ids,
                -action.dependency_proximity,
                not action.timeline_evidence_ids,
                -int(operation_terms.get(action.operation, action.operation) in evidence_text),
                "independent confirmation" not in action.rationale.casefold(),
                action.operation,
                str(action.action_id),
            ),
        )
        output = ReasoningResponse(
            proposals=(
                (
                    HypothesisProposal(
                        description=(
                            "An untested "
                            + ranked[0].operation
                            + " mechanism is plausible from the retrieved observations."
                        ),
                        failure_domain=FailureDomain.UNKNOWN,
                        affected_resource=ranked[0].resource,
                        originating_resource=None,
                        supporting_evidence_ids=(),
                        contradictory_evidence_ids=(),
                        contextual_evidence_ids=(),
                        test_sources=(ranked[0].operation,),
                        testable_predictions=(
                            "A scoped read may provide a discriminating observation.",
                        ),
                        missing_evidence=("A discriminating source observation",),
                        rationale=(
                            "Simulated evidence and dependency policy; hypothesis is untested."
                        ),
                    ),
                )
                if ranked
                and not any(
                    h.get("proposed_failure_domain") == "unknown" for h in context.hypotheses
                )
                else ()
            ),
            revisions=(),
            ranked_action_ids=tuple(action.action_id for action in ranked),
            decision_summary="Simulated provider ranked only the supplied eligible actions.",
            uncertainty=(
                "Simulated deterministic policy; not genuine model reasoning."
                if options
                else "No eligible catalog action was supplied."
            ),
            recommend_continue=bool(options),
        )
        encoded = json.dumps(output.model_dump(mode="json"), separators=(",", ":"))
        estimated_input = max(1, (len(request.user_prompt.encode()) + 3) // 4)
        estimated_output = max(1, (len(encoded.encode()) + 3) // 4)
        return ProviderResponse(
            output=output_model.model_validate(output.model_dump()),
            model_id=self.model_id,
            usage=ProviderUsage(
                input_tokens=estimated_input,
                output_tokens=estimated_output,
                measurement="estimated",
            ),
            attempts=1,
        )
