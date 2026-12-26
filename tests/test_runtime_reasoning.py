"""Exercise the injected provider through the actual bounded controller."""

from uuid import uuid4

import pytest

from app.assessment.engine import assess
from app.assessment.models import Policy
from app.config import Settings
from app.demo_diagnosis import prepare
from app.demo_planning import scenario
from app.hypotheses.context import build_context
from app.hypotheses.planner import plan
from app.hypotheses.reasoning import ReasoningContext, ReasoningResponse
from app.providers.base import ProviderError, ProviderResponse, ProviderUsage
from app.providers.simulated import SimulatedReasoningProvider
from app.tools.registry import ToolRequest
from app.workflow.controller import investigate, resume
from app.workflow.discovery import discover_initial
from app.workflow.execution import Limits


class SelectingProvider:
    model_id = "test-evidence-selector-v1"

    def __init__(self):
        self.contexts = []
        self.instructions = []

    async def generate_structured(self, request, output_model):
        context = ReasoningContext.model_validate_json(request.user_prompt)
        self.contexts.append(context)
        self.instructions.append(request.system_instruction)
        options = list(context.eligible_actions)
        selected = options[-1] if options else None
        proposals = ()
        if selected:
            proposals = (
                {
                    "description": (
                        "An untested synthetic mechanism needs a read; api_key=sk-abcdefghijklmnop"
                    ),
                    "failure_domain": "unknown",
                    "affected_resource": context.signal["resource_id"],
                    "originating_resource": None,
                    "supporting_evidence_ids": [],
                    "contradictory_evidence_ids": [],
                    "contextual_evidence_ids": [],
                    "test_sources": [selected.operation],
                    "testable_predictions": [
                        "The selected source will contain a related observation."
                    ],
                    "missing_evidence": ["Independent source observation"],
                    "rationale": "Untested proposal; the observation is needed to evaluate it.",
                },
            )
        output = ReasoningResponse(
            proposals=proposals,
            revisions=(),
            ranked_action_ids=tuple(item.action_id for item in reversed(options)),
            decision_summary="Selected a supplied eligible action for a scoped read.",
            uncertainty="Proposal remains untested pending retrieved evidence.",
            recommend_continue=bool(options),
        )
        return ProviderResponse(
            output=output_model.model_validate(output.model_dump()),
            model_id=self.model_id,
            usage=ProviderUsage(input_tokens=90, output_tokens=45, measurement="provider_reported"),
            attempts=1,
        )


class EvidenceRouteProvider(SelectingProvider):
    async def generate_structured(self, request, output_model):
        context = ReasoningContext.model_validate_json(request.user_prompt)
        self.contexts.append(context)
        content = " ".join(item.content.casefold() for item in context.evidence)
        target = "pipelines" if "pipeline" in content else "schema"
        selected = next(item for item in context.eligible_actions if item.operation == target)
        output = ReasoningResponse(
            proposals=(
                {
                    "description": f"An untested {target} mechanism needs a scoped observation.",
                    "failure_domain": "unknown",
                    "affected_resource": context.signal["resource_id"],
                    "originating_resource": None,
                    "supporting_evidence_ids": [],
                    "contradictory_evidence_ids": [],
                    "contextual_evidence_ids": [],
                    "test_sources": [target],
                    "testable_predictions": ["A related event will be present."],
                    "missing_evidence": ["A scoped source observation"],
                    "rationale": "Evidence indicates which observation could discriminate.",
                },
            ),
            revisions=(),
            ranked_action_ids=(selected.action_id,),
            decision_summary=f"Prioritized the {target} catalog source from retrieved evidence.",
            uncertainty="This hypothesis is untested.",
            recommend_continue=True,
        )
        return ProviderResponse(
            output=output_model.model_validate(output.model_dump()),
            model_id=self.model_id,
            usage=ProviderUsage(input_tokens=80, output_tokens=40, measurement="provider_reported"),
            attempts=1,
        )


def test_provider_runs_inside_controller_and_cannot_execute_tools(tmp_path):
    ctx = scenario(
        tmp_path,
        {
            "quality": [{"check": "temperature", "outcome": "failed", "observed": 99}],
            "pipelines": [{"pipeline": "decode", "run": "night", "status": "failed"}],
            "schema": [],
            "logs": [{"message": "authorization: Bearer abcdefghijklmnop"}],
            "cloud": [],
        },
        [],
        resource="coldchain",
    )
    state, store, gateway, policy, assessment = ctx
    state.original_signal.source_metadata["api_key"] = "sk-abcdefghijklmnop"
    selected = discover_initial(state, store, gateway, policy, max_reads=1)
    assert selected == ["logs"]
    assessment = assess(state, store, policy)
    initial = plan(state, store, gateway, policy, assessment)
    settings = Settings(_env_file=None, reasoning_mode="simulated_ai")
    gateway._state_settings = settings
    provider = SelectingProvider()
    result = investigate(
        state,
        store,
        gateway,
        initial,
        limits=Limits(iterations=1),
        provider=provider,
    )

    assert provider.contexts
    assert provider.instructions
    assert "Ranked action IDs must be a subset" in provider.instructions[0]
    assert "Do not invent IDs or citations" in provider.instructions[0]
    prompt = provider.contexts[0].model_dump_json()
    assert "sk-abcdefghijklmnop" not in prompt
    assert "Bearer abcdefghijklmnop" not in prompt
    assert result.reason in {"budget_exhausted", "low_value"}
    assert result.reasoning_mode == "simulated_ai"
    assert result.usage.model_calls == 1
    assert result.usage.token_usage == 135
    assert result.reasoning_events[0].status == "succeeded"
    assert result.reasoning_events[0].selected_action_id == result.steps[0].action_id
    assert result.hypothesis_events
    assert any(event.kind == "evaluated" for event in result.hypothesis_events)
    assert result.steps[0].selection_method == "simulated_ai"
    assert result.steps[0].request_id == state.tool_calls[-1].request_id
    assert len(result.active_hypotheses) >= 1
    assert any(h.status == "untested" for h in result.active_hypotheses)
    assert all("sk-abcdefghijklmnop" not in h.description for h in result.active_hypotheses)
    assert all(
        action.action_id in {option.action_id for option in provider.contexts[0].eligible_actions}
        for action in initial.actions
    )


@pytest.mark.parametrize(
    "pair_id,left,right",
    [
        ("pipeline-v-schema-01", "pipeline task failed upstream", "schema contract changed"),
        ("pipeline-v-schema-02", "pipeline retry was exhausted", "schema column is missing"),
        ("pipeline-v-schema-03", "pipeline publish is blocked", "schema type mismatch"),
        ("pipeline-v-schema-04", "pipeline execution timed out", "schema field became nullable"),
        (
            "pipeline-v-schema-05",
            "pipeline run failed at extract",
            "schema validation rejected the row",
        ),
        ("pipeline-v-schema-06", "pipeline dependency task failed", "schema drift was observed"),
    ],
)
def test_six_paired_evidence_scenarios_change_controller_action(tmp_path, pair_id, left, right):
    selected_paths = []
    for label, message, expected in (("a", left, "pipelines"), ("b", right, "schema")):
        root = tmp_path / f"{pair_id}-{label}"
        root.mkdir()
        ctx = scenario(
            root,
            {
                "logs": [{"message": message}],
                "pipelines": [{"pipeline": "route", "run": "r1", "status": "failed"}],
                "schema": [
                    {
                        "dataset": "operations",
                        "table": "routes",
                        "version": "v1",
                        "columns": [{"name": "id", "type": "string", "nullable": False}],
                    }
                ],
            },
            [],
            resource="coldchain",
        )
        state, store, gateway, policy, assessment = ctx
        discover_initial(state, store, gateway, policy, max_reads=1)
        from app.hypotheses.planner import plan

        initial = plan(state, store, gateway, policy, assess(state, store, policy))
        gateway._state_settings = Settings(_env_file=None, reasoning_mode="simulated_ai")
        provider = EvidenceRouteProvider()
        result = investigate(
            state,
            store,
            gateway,
            initial,
            limits=Limits(iterations=1),
            provider=provider,
        )
        assert result.reasoning_events[0].status == "succeeded"
        assert result.steps[0].tool.startswith("feed_")
        assert state.tool_calls[-1].execution_status.value == "succeeded"
        selected_paths.append(state.tool_calls[-1].operation)
        assert selected_paths[-1] == expected
    assert selected_paths == ["pipelines", "schema"]


def test_timeline_and_dependency_evidence_are_attached_to_candidate_actions(tmp_path):
    state, store, gateway = prepare(
        tmp_path,
        {
            "logs": [{"message": "upstream route-feed timed out"}],
            "dependencies": [{"target": "route-feed", "relationship": "data_flow"}],
            "pipelines": [
                {"pipeline": "route-feed", "run": "r1", "task": "publish", "status": "failed"}
            ],
            "quality": [{"check": "routes", "observed": 99, "outcome": "failed"}],
            "schema": [],
        },
        [],
        resource="coldchain",
        others=["route-feed"],
    )
    from app.assessment.models import Policy
    from app.hypotheses.planner import plan

    policy = Policy(as_of="2026-04-01T11:03:00Z", window_seconds=900)
    for operation in ("logs", "pipelines", "dependencies"):
        gateway.execute(
            ToolRequest(
                investigation_id=state.investigation_id,
                tool_id="audit_" + operation,
                operation=operation,
                resource="coldchain",
            )
        )
    initial = plan(state, store, gateway, policy, assess(state, store, policy))
    context = build_context(state, store, gateway, initial)

    on_alert = [item for item in context.eligible_actions if item.resource == "coldchain"]
    upstream = [item for item in context.eligible_actions if item.resource == "route-feed"]
    assert on_alert and all(item.timeline_evidence_ids for item in on_alert)
    assert upstream and any(item.dependency_evidence_ids for item in upstream), (
        context.dependency_edges
    )
    assert set(context.evidence[0].evidence_id for _ in on_alert) <= {
        evidence_id for item in on_alert for evidence_id in item.timeline_evidence_ids
    }


@pytest.mark.parametrize("relation", ["timeline", "dependency"])
def test_runtime_context_relation_changes_selected_resource(tmp_path, relation):
    data = {
        "logs": [{"resource": "coldchain", "message": "upstream observation recorded"}],
        "pipelines": [
            {"resource": "coldchain", "pipeline": "route-feed", "run": "r1", "status": "failed"}
        ],
        "dependencies": [
            {"resource": "route-feed", "target": "coldchain", "relationship": "data_flow"}
        ],
        "schema": [],
    }
    state, store, gateway = prepare(
        tmp_path,
        data,
        [],
        resource="coldchain",
        others=["route-feed"],
    )
    policy = Policy(as_of="2026-04-01T11:03:00Z", window_seconds=900)
    operations = [
        ("pipelines", "coldchain"),
        ("logs", "coldchain") if relation == "timeline" else ("dependencies", "route-feed"),
    ]
    for operation, resource in operations:
        gateway.execute(
            ToolRequest(
                investigation_id=state.investigation_id,
                tool_id="audit_" + operation,
                operation=operation,
                resource=resource,
            )
        )
    initial = plan(state, store, gateway, policy, assess(state, store, policy))
    context = build_context(state, store, gateway, initial)
    if relation == "timeline":
        related = [item for item in context.eligible_actions if item.resource == "coldchain"]
        assert related and any(item.timeline_evidence_ids for item in related)
    else:
        related = [item for item in context.eligible_actions if item.resource == "route-feed"]
        assert related and any(item.dependency_evidence_ids for item in related)
    gateway._state_settings = Settings(_env_file=None, reasoning_mode="simulated_ai")
    result = investigate(
        state,
        store,
        gateway,
        initial,
        limits=Limits(iterations=1),
        provider=SimulatedReasoningProvider(),
    )
    assert result.steps
    if relation == "dependency":
        assert state.tool_calls[-1].resource_id == "route-feed"
    else:
        selected_id = result.reasoning_events[0].selected_action_id
        assert selected_id in {
            item.action_id for item in context.eligible_actions if item.timeline_evidence_ids
        }
        assert state.tool_calls[-1].resource_id == "coldchain"


def test_unknown_model_outcome_is_persisted_and_not_replayed(tmp_path):
    ctx = scenario(
        tmp_path,
        {
            "logs": [{"message": "pipeline publish failed"}],
            "pipelines": [{"pipeline": "route", "run": "r1", "status": "failed"}],
            "schema": [],
        },
        [],
        resource="coldchain",
    )
    state, store, gateway, policy, assessment = ctx
    discover_initial(state, store, gateway, policy, max_reads=2)
    assessment = assess(state, store, policy)
    from app.hypotheses.planner import plan

    initial = plan(state, store, gateway, policy, assessment)
    gateway._state_settings = Settings(_env_file=None, reasoning_mode="simulated_ai")

    class InterruptedProvider:
        model_id = "interrupted-test-provider"

        def __init__(self):
            self.calls = 0

        async def generate_structured(self, request, output_model):
            self.calls += 1
            raise KeyboardInterrupt

    provider = InterruptedProvider()
    with pytest.raises(KeyboardInterrupt):
        investigate(state, store, gateway, initial, provider=provider)
    pending = store.checkpoint(state.investigation_id)
    assert pending.model_pending and pending.reason == "model_outcome_unknown"
    assert pending.usage.model_calls == 1 and pending.usage.estimated_token_usage > 0

    from app.adapters.catalog import Catalog
    from app.tools.registry import Registry

    registry = Registry()
    Catalog.load(tmp_path / "exports").register(registry, tmp_path / "exports", store.path)
    recovered = resume(
        store,
        state.investigation_id,
        state.original_signal,
        registry,
        frozenset({"coldchain"}),
        Settings(_env_file=None, reasoning_mode="simulated_ai"),
    )
    assert recovered == pending
    assert provider.calls == 1


@pytest.mark.parametrize(
    "fallback,expected",
    [("stop", "provider_failure"), ("deterministic", "no_eligible_actions")],
)
def test_provider_failure_is_explicit_and_fallback_is_audited(tmp_path, fallback, expected):
    ctx = scenario(
        tmp_path,
        {
            "logs": [{"message": "pipeline publish failed"}],
            "pipelines": [{"pipeline": "route", "run": "r1", "status": "failed"}],
            "schema": [],
        },
        [],
        resource="coldchain",
    )
    state, store, gateway, policy, _ = ctx
    discover_initial(state, store, gateway, policy, max_reads=2)
    initial = plan(state, store, gateway, policy, assess(state, store, policy))
    gateway._state_settings = Settings(
        _env_file=None,
        reasoning_mode="simulated_ai",
        reasoning_fallback=fallback,
    )

    class FailedProvider:
        model_id = "synthetic-failure-provider"

        async def generate_structured(self, request, output_model):
            raise ProviderError("safe synthetic error", code="unavailable", attempts=2)

    result = investigate(state, store, gateway, initial, provider=FailedProvider())
    assert result.reason == expected
    assert result.reasoning_events[0].status == "failed"
    assert result.reasoning_events[0].attempts == 2
    assert result.reasoning_events[0].fallback == (fallback == "deterministic")
    if fallback == "deterministic":
        assert "deterministic reasoning continued" in result.reasoning_events[0].summary
    assert not result.steps


def test_model_attempts_and_reported_usage_survive_response_rejection(tmp_path):
    ctx = scenario(
        tmp_path,
        {
            "logs": [{"message": "pipeline publish failed"}],
            "pipelines": [{"pipeline": "route", "run": "r1", "status": "failed"}],
            "schema": [],
        },
        [],
        resource="coldchain",
    )
    state, store, gateway, policy, _ = ctx
    discover_initial(state, store, gateway, policy, max_reads=1)
    initial = plan(state, store, gateway, policy, assess(state, store, policy))
    gateway._state_settings = Settings(_env_file=None, reasoning_mode="simulated_ai")

    class InvalidResponseAfterRetries:
        model_id = "synthetic-retried-provider"

        async def generate_structured(self, request, output_model):
            output = ReasoningResponse(
                proposals=(),
                revisions=(),
                ranked_action_ids=(uuid4(),),
                decision_summary="This test response cites an unavailable action.",
                uncertainty="The response must be rejected at the controller boundary.",
                recommend_continue=True,
            )
            return ProviderResponse(
                output=output_model.model_validate(output.model_dump()),
                model_id=self.model_id,
                usage=ProviderUsage(
                    input_tokens=37,
                    output_tokens=13,
                    measurement="provider_reported",
                ),
                attempts=3,
            )

    result = investigate(state, store, gateway, initial, provider=InvalidResponseAfterRetries())

    event = result.reasoning_events[0]
    assert event.status == "invalid"
    assert event.attempts == 3
    assert event.usage_measurement == "provider_reported"
    assert event.input_tokens == 37 and event.output_tokens == 13
    assert event.reserved_tokens == 0
    assert result.usage.model_calls == 3
    assert result.usage.token_usage == 50


def test_total_token_budget_prevents_provider_dispatch(tmp_path):
    ctx = scenario(
        tmp_path,
        {"logs": [{"message": "pipeline failed"}], "pipelines": [], "schema": []},
        [],
        resource="coldchain",
    )
    state, store, gateway, policy, _ = ctx
    state.budget = state.budget.model_copy(update={"max_token_usage": 1})
    discover_initial(state, store, gateway, policy, max_reads=1)
    initial = plan(state, store, gateway, policy, assess(state, store, policy))
    gateway._state_settings = Settings(_env_file=None, reasoning_mode="simulated_ai")

    class MustNotRun:
        model_id = "never-called"

        async def generate_structured(self, request, output_model):
            raise AssertionError("provider dispatched despite exhausted token budget")

    result = investigate(state, store, gateway, initial, provider=MustNotRun())
    assert result.reason == "model_budget_exhausted"
    assert result.usage.model_calls == 0


def test_missing_provider_credentials_stop_without_external_dispatch(tmp_path):
    ctx = scenario(
        tmp_path,
        {"logs": [{"message": "pipeline failed"}], "pipelines": [], "schema": []},
        [],
        resource="coldchain",
    )
    state, store, gateway, policy, _ = ctx
    discover_initial(state, store, gateway, policy, max_reads=1)
    initial = plan(state, store, gateway, policy, assess(state, store, policy))
    gateway._state_settings = Settings(
        _env_file=None,
        reasoning_mode="ai_assisted",
        model_provider="openai_compatible",
        model_identifier="test-configured-model",
        model_api_key=None,
    )
    result = investigate(state, store, gateway, initial)

    assert result.reason == "provider_failure"
    assert result.usage.model_calls == 0
    assert result.reasoning_events[0].attempts == 0
    assert result.reasoning_events[0].status == "failed"
    assert result.reasoning_events[0].summary == "Provider configuration unavailable."
