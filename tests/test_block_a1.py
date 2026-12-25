"""Block A.1 controller-boundary tests; providers here are test doubles, not LLM runs."""

import json
from uuid import UUID, uuid4

import pytest

from app.assessment.engine import assess
from app.assessment.models import Policy
from app.config import Settings
from app.demo_diagnosis import prepare
from app.hypotheses.planner import plan
from app.hypotheses.reasoning import (
    HypothesisProposal,
    HypothesisRevision,
    ReasoningContext,
    ReasoningResponse,
)
from app.providers.base import ProviderResponse, ProviderUsage
from app.providers.openai_compatible import OpenAICompatibleProvider
from app.providers.simulated import SimulatedReasoningProvider
from app.schemas.enums import FailureDomain, HypothesisStatus
from app.tools.registry import SourceError, ToolRequest
from app.workflow.controller import investigate
from app.workflow.diagnose import diagnose
from app.workflow.discovery import discover_initial
from app.workflow.execution import Limits

POLICY = Policy(as_of="2026-04-01T11:03:00Z", window_seconds=900)


def _case(tmp_path, exports, *, name="case", resource="coldchain", others=()):
    root = tmp_path / name
    root.mkdir()
    return prepare(root, exports, [], resource=resource, others=others)


def _read(state, gateway, operation, resource=None):
    source = next(item for item in gateway.source_descriptions() if item["operation"] == operation)
    return gateway.execute(
        ToolRequest(
            investigation_id=state.investigation_id,
            tool_id=source["tool_id"],
            operation=operation,
            resource=resource or state.original_signal.resource_id,
        )
    )


def _provider_output(
    context, *, operation=None, proposals=(), revisions=(), summary="Test response"
):
    selected = next(
        (
            item
            for item in context.eligible_actions
            if operation is None or item.operation == operation
        ),
        None,
    )
    ranked = tuple(
        ([selected.action_id] if selected else [])
        + [item.action_id for item in context.eligible_actions if item != selected]
    )
    return ReasoningResponse(
        proposals=tuple(proposals),
        revisions=tuple(revisions),
        ranked_action_ids=ranked,
        decision_summary=summary,
        uncertainty="Synthetic provider result; no causal verification claimed.",
        recommend_continue=bool(ranked),
    )


class OutputProvider:
    """A controllable provider boundary used only for response-contract tests."""

    model_id = "block-a1-test-provider"

    def __init__(self, make_output):
        self.make_output = make_output
        self.contexts = []

    async def generate_structured(self, request, output_model):
        context = ReasoningContext.model_validate_json(request.user_prompt)
        self.contexts.append(context)
        output = self.make_output(context, output_model, len(self.contexts))
        return ProviderResponse(
            output=output,
            model_id=self.model_id,
            usage=ProviderUsage(input_tokens=20, output_tokens=10, measurement="estimated"),
            attempts=1,
        )


def _base_proposal(context, description="An unverified mechanism needs a scoped read."):
    operations = tuple(sorted({item.operation for item in context.eligible_actions}))
    return HypothesisProposal(
        description=description,
        failure_domain=FailureDomain.UNKNOWN,
        affected_resource=context.signal["resource_id"],
        originating_resource=None,
        supporting_evidence_ids=(),
        contradictory_evidence_ids=(),
        contextual_evidence_ids=(),
        test_sources=operations or ("logs",),
        testable_predictions=("A scoped source may provide a discriminating observation.",),
        missing_evidence=("Independent source evidence",),
        rationale="This is a provisional test hypothesis.",
    )


def _start_simulated(state, gateway):
    gateway._state_settings = Settings(_env_file=None, reasoning_mode="simulated_ai")


def _initial_plan(state, store, gateway):
    return plan(state, store, gateway, POLICY, assess(state, store, POLICY))


def test_initial_collection_changes_sources_with_retrieved_evidence(tmp_path):
    schema_state, schema_store, schema_gateway = _case(
        tmp_path,
        {
            "logs": [{"message": "SQL syntax error in transformation", "severity": "error"}],
            "schema": [
                {
                    "dataset": "ops",
                    "table": "routes",
                    "version": "v1",
                    "columns": [{"name": "route_id", "type": "STRING", "nullable": False}],
                }
            ],
            "configuration": [{"version": "cfg1", "environment": "prod", "settings": {}}],
        },
        name="schema-adaptive",
    )
    access_state, access_store, access_gateway = _case(
        tmp_path,
        {
            "logs": [{"message": "read denied for workload identity", "severity": "error"}],
            "configuration": [
                {
                    "version": "cfg1",
                    "environment": "prod",
                    "settings": {"identity": "worker", "allowed": False},
                    "changes": {"allowed": False},
                }
            ],
            "schema": [
                {
                    "dataset": "ops",
                    "table": "routes",
                    "version": "v1",
                    "columns": [{"name": "route_id", "type": "STRING", "nullable": False}],
                }
            ],
        },
        name="access-adaptive",
    )

    schema_reads = discover_initial(schema_state, schema_store, schema_gateway, POLICY, max_reads=2)
    access_reads = discover_initial(access_state, access_store, access_gateway, POLICY, max_reads=2)

    assert schema_reads == ["logs", "schema"]
    assert access_reads == ["logs", "configuration"]


def test_initial_collection_traverses_only_observed_upstream_scope(tmp_path):
    state, store, gateway = _case(
        tmp_path,
        {
            "logs": [
                {
                    "message": "Parcel read failed while warehouse-east was unavailable",
                    "severity": "error",
                }
            ],
            "dependencies": [
                {
                    "resource": "warehouse-east",
                    "target": "coldchain",
                    "relationship": "data_flow",
                }
            ],
            "cloud": [
                {
                    "resource": "warehouse-east",
                    "kind": "health",
                    "service": "warehouse-east",
                    "status": "unavailable",
                }
            ],
        },
        resource="coldchain",
        others=("warehouse-east",),
    )

    selected = discover_initial(state, store, gateway, POLICY, max_reads=4)

    assert selected == ["logs", "dependencies", "cloud", "cloud"]
    assert {call.resource_id for call in state.tool_calls} <= {"coldchain", "warehouse-east"}


def _bad_proposal(evidence_ids, *, rationale="No unsupported citation."):
    # model_construct simulates an untrusted adapter violating its typed contract.
    return HypothesisProposal.model_construct(
        description="An unverified contract may explain the signal.",
        failure_domain=FailureDomain.SCHEMA_CONTRACT,
        affected_resource="coldchain",
        originating_resource=None,
        supporting_evidence_ids=tuple(evidence_ids),
        contradictory_evidence_ids=(),
        contextual_evidence_ids=(),
        test_sources=("schema",),
        testable_predictions=(),
        missing_evidence=(),
        rationale=rationale,
    )


def _bad_response(*, proposals=(), revisions=(), summary="Rejected test response"):
    return ReasoningResponse.model_construct(
        proposals=tuple(proposals),
        revisions=tuple(revisions),
        ranked_action_ids=(),
        decision_summary=summary,
        uncertainty="Test-only malformed provider contract.",
        recommend_continue=True,
    )


@pytest.mark.parametrize(
    "reference_kind", ["nonexistent", "not_retrieved", "foreign", "failed_call"]
)
def test_a12_unretrieved_evidence_references_are_rejected_and_audited(tmp_path, reference_kind):
    exports = {
        "logs": [{"message": "query error", "severity": "error", "error_code": "400"}],
        "schema": None if reference_kind == "failed_call" else [],
    }
    state, store, gateway = _case(tmp_path, exports, name="current")
    _read(state, gateway, "logs")
    if reference_kind == "failed_call":
        failed = _read(state, gateway, "schema")
        assert failed.status.value == "failed"
        fabricated = failed.tool_call_id
    elif reference_kind == "foreign":
        other_state, other_store, other_gateway = _case(tmp_path, exports, name="other")
        other_read = _read(other_state, other_gateway, "logs")
        fabricated = other_read.evidence[0].evidence_id
        assert other_store.list_evidence(other_state.investigation_id, limit=10)
    else:
        fabricated = uuid4()
    _start_simulated(state, gateway)
    initial = _initial_plan(state, store, gateway)
    initial_call_count = len(state.tool_calls)

    def answer(context, _model, _call):
        valid = context.evidence[0].evidence_id
        refs = (valid, fabricated) if reference_kind == "not_retrieved" else (fabricated,)
        return _bad_response(proposals=(_bad_proposal(refs),))

    result = investigate(state, store, gateway, initial, provider=OutputProvider(answer))

    assert result.reason == "invalid_model_response"
    assert result.reasoning_events[-1].status == "invalid"
    assert result.reasoning_events[-1].fallback is False
    assert len(state.tool_calls) == initial_call_count
    assert not result.active_hypotheses
    assert fabricated not in {
        evidence_id
        for hypothesis in result.active_hypotheses
        for evidence_id in hypothesis.supporting_evidence_ids
    }
    persisted_ids = {item.evidence_id for item in store.list_evidence(state.investigation_id)}
    assert fabricated not in persisted_ids
    assert all(
        call.investigation_id == state.investigation_id
        for call in store.history(state.investigation_id)
    )
    report = diagnose(store, state.investigation_id, state.original_signal)
    assert fabricated not in {item.evidence_id for item in report.evidence_references}
    if reference_kind == "failed_call":
        failed_event = next(event for event in report.timeline if event.event_id == fabricated)
        assert failed_event.status == "failed"
        assert failed_event.evidence_references == []


@pytest.mark.parametrize("location", ["revision", "action_rationale", "invalid_format"])
def test_a12_invalid_revision_and_rationale_references_are_rejected(tmp_path, location):
    exports = {
        "logs": [{"message": "schema query failed", "severity": "error", "error_code": "400"}],
        "pipelines": [
            {"pipeline": "routes", "run": "r1", "status": "failed", "message": "query rejected"}
        ],
        "schema": [],
    }
    state, store, gateway = _case(tmp_path, exports)
    _read(state, gateway, "logs")
    _start_simulated(state, gateway)
    initial = _initial_plan(state, store, gateway)
    fabricated = uuid4()

    def answer(context, _model, call):
        if call == 1:
            return _provider_output(
                context,
                operation="pipelines",
                proposals=(_base_proposal(context),),
                summary="Propose an untested mechanism and retrieve pipeline history.",
            )
        hypothesis_id = UUID(context.hypotheses[-1]["hypothesis_id"])
        if location == "revision":
            revision = HypothesisRevision.model_construct(
                hypothesis_id=hypothesis_id,
                supporting_evidence_ids=(fabricated,),
                contradictory_evidence_ids=(),
                contextual_evidence_ids=(),
                status=HypothesisStatus.INCONCLUSIVE,
                rationale="A later read challenges the earlier hypothesis.",
            )
            return _bad_response(revisions=(revision,))
        if location == "action_rationale":
            return _bad_response(summary=f"Evidence ID: {fabricated}")
        proposal = _bad_proposal(("not-a-uuid",))
        return _bad_response(proposals=(proposal,))

    result = investigate(
        state,
        store,
        gateway,
        initial,
        limits=Limits(iterations=2),
        provider=OutputProvider(answer),
    )

    assert result.reason == "invalid_model_response"
    assert result.reasoning_events[-1].status == "invalid"
    assert not any(
        fabricated in hypothesis.supporting_evidence_ids for hypothesis in result.active_hypotheses
    )
    assert any(step.status.value == "succeeded" for step in result.steps)


def test_a12_invalid_response_uses_explicit_deterministic_fallback(tmp_path):
    state, store, gateway = _case(
        tmp_path,
        {"logs": [{"message": "schema query failed", "severity": "error"}], "schema": []},
    )
    _read(state, gateway, "logs")
    gateway._state_settings = Settings(
        _env_file=None, reasoning_mode="simulated_ai", reasoning_fallback="deterministic"
    )
    initial = _initial_plan(state, store, gateway)
    forged = uuid4()
    provider = OutputProvider(
        lambda context, _model, _call: _bad_response(proposals=(_bad_proposal((forged,)),))
    )

    result = investigate(state, store, gateway, initial, provider=provider)

    assert result.reasoning_events[0].status == "invalid"
    assert result.reasoning_events[0].fallback
    assert all(forged not in item.supporting_evidence_ids for item in result.active_hypotheses)
    assert all(step.selection_method == "fallback" for step in result.steps)


class EvidenceDrivenProvider:
    """Context-only rule provider; never receives scenario names or answer labels."""

    model_id = "context-rule-test-double"

    def __init__(self):
        self.contexts = []

    async def generate_structured(self, request, output_model):
        context = ReasoningContext.model_validate_json(request.user_prompt)
        self.contexts.append(context)
        text = " ".join(item.content.casefold() for item in context.evidence)
        failed_sources = {
            row.get("tool_id") for row in context.prior_actions if row.get("status") != "succeeded"
        }
        available = list(context.eligible_actions)
        if failed_sources:
            preferred = "cloud"
        elif any(row.source.endswith("configuration") for row in context.evidence):
            config_events = [
                row.event_time
                for row in context.evidence
                if row.source.endswith("configuration") and row.event_time
            ]
            preferred = (
                "repository"
                if config_events and min(config_events) < context.signal["timestamp"]
                else "cloud"
            )
        elif "compatible" in text and "incompatible" not in text:
            preferred = "pipelines"
        elif any(row.get("against") for row in context.assessment.get("domains", [])):
            preferred = "configuration"
        elif "permission denied" in text or "authorization" in text or "403" in text:
            preferred = "configuration"
        elif "deploy" in text or "commit" in text:
            preferred = "repository"
        elif "upstream" in text or "dependency" in text:
            preferred = "dependencies"
        elif "schema" in text or "contract" in text or "compatible" in text:
            preferred = "schema"
        elif "recovered" in text or "succeeded" in text:
            preferred = "pipelines"
        elif "change preceded" in text or "configuration change" in text:
            preferred = "configuration"
        elif "failure predates" in text:
            preferred = "repository"
        elif "pipeline" in text:
            preferred = "pipelines"
        else:
            preferred = available[0].operation if available else ""
        selected = next((item for item in available if item.operation == preferred), None)
        if selected is None and available:
            selected = available[0]
        model_hypotheses = [
            row for row in context.hypotheses if "model_proposal" in row.get("sources", [])
        ]
        proposals = []
        revisions = []
        if not model_hypotheses:
            proposals.append(_base_proposal(context))
        signal_time = context.signal.get("timestamp")
        later_deployment = any(
            row.source.endswith("repository") and row.event_time and row.event_time > signal_time
            for row in context.evidence
        )
        contrary_ids = tuple(
            UUID(value)
            for domain in context.assessment.get("domains", [])
            for value in domain.get("against", [])
        )
        needs_revision = (
            bool(contrary_ids)
            or any(
                word in text
                for word in ("compatible", "permission denied", "after failure", "recovered")
            )
            or later_deployment
        )
        if model_hypotheses and needs_revision:
            hypothesis_id = UUID(model_hypotheses[0]["hypothesis_id"])
            latest = next(
                (
                    row.evidence_id
                    for row in context.evidence
                    if "compatible" in row.content.casefold()
                    or (later_deployment and row.source.endswith("repository"))
                    or (
                        "permission denied" in text
                        and "permission denied" in row.content.casefold()
                    )
                ),
                context.evidence[-1].evidence_id,
            )
            revisions.append(
                HypothesisRevision(
                    hypothesis_id=hypothesis_id,
                    supporting_evidence_ids=(),
                    contradictory_evidence_ids=contrary_ids,
                    contextual_evidence_ids=(latest,),
                    status=HypothesisStatus.INCONCLUSIVE,
                    rationale=(
                        "The new observation changes the hypothesis assessment; "
                        "it is not causal proof."
                    ),
                )
            )
            if "permission denied" in text:
                supported = tuple(
                    UUID(value)
                    for finding in context.assessment.get("findings", [])
                    if finding.get("role") == "support"
                    for value in finding.get("evidence_ids", [])
                )
                if supported:
                    proposals.append(
                        HypothesisProposal(
                            description="An authorization denial may explain the failed operation.",
                            failure_domain=FailureDomain.AUTHORIZATION,
                            affected_resource=context.signal["resource_id"],
                            originating_resource=None,
                            supporting_evidence_ids=(supported[-1],),
                            contradictory_evidence_ids=(),
                            contextual_evidence_ids=(),
                            test_sources=tuple(sorted({item.operation for item in available}))
                            or ("logs",),
                            testable_predictions=(
                                "A scoped access record can distinguish denial "
                                "from schema mismatch.",
                            ),
                            missing_evidence=("Independent authorization outcome",),
                            rationale=(
                                "Observed text describes an access denial; "
                                "causality remains unverified."
                            ),
                        )
                    )
        result = _provider_output(
            context,
            operation=selected.operation if selected else None,
            proposals=tuple(proposals),
            revisions=tuple(revisions),
            summary="Selected an available action from current evidence context.",
        )
        return ProviderResponse(
            output=output_model.model_validate(result.model_dump()),
            model_id=self.model_id,
            usage=ProviderUsage(input_tokens=30, output_tokens=20, measurement="estimated"),
            attempts=1,
        )


def test_a16_schema_hypothesis_is_revised_after_compatible_schema_and_access_evidence(tmp_path):
    state, store, gateway = _case(
        tmp_path,
        {
            "logs": [
                {
                    "message": "query failed after a reported schema mismatch",
                    "severity": "error",
                    "error_code": "400",
                }
            ],
            "schema": [
                {
                    "dataset": "ops",
                    "table": "routes",
                    "version": "v1",
                    "contract": "compatible",
                    "columns": [{"name": "route_id", "type": "string", "nullable": False}],
                }
            ],
            "pipelines": [
                {
                    "pipeline": "routes",
                    "run": "r1",
                    "status": "failed",
                    "message": "permission denied for service role",
                }
            ],
            "configuration": [
                {"version": "v1", "environment": "test", "settings": {"policy": "deny"}}
            ],
        },
    )
    _read(state, gateway, "logs")
    initial_evidence = {item.evidence_id for item in state.evidence_references}
    _start_simulated(state, gateway)
    initial = _initial_plan(state, store, gateway)
    provider = EvidenceDrivenProvider()

    result = investigate(
        state, store, gateway, initial, limits=Limits(iterations=3), provider=provider
    )

    assert [step.status.value for step in result.steps][:2] == ["succeeded", "succeeded"], (
        result.reason,
        [(step.tool, step.status.value) for step in result.steps],
        [(event.status, event.summary) for event in result.reasoning_events],
        [(item.description, item.status, item.test_sources) for item in result.active_hypotheses],
    )
    assert [step.tool.removeprefix("audit_") for step in result.steps][:2] == [
        "schema",
        "pipelines",
    ]
    schema_hypotheses = [
        item for item in result.active_hypotheses if "unverified mechanism" in item.description
    ]
    assert schema_hypotheses
    revised = schema_hypotheses[0]
    assert revised.status == HypothesisStatus.INCONCLUSIVE
    assert initial_evidence <= {item.evidence_id for item in state.evidence_references}
    schema_read = next(step for step in result.steps if step.tool == "audit_schema")
    assert schema_read.evidence
    assert schema_read.evidence[0] in revised.contextual_evidence_ids
    assert any(event.revisions for event in result.reasoning_events)
    assert any(
        item.proposed_failure_domain == FailureDomain.AUTHORIZATION
        for item in result.active_hypotheses
    )
    assert not any(item.status == HypothesisStatus.SUPPORTED for item in result.active_hypotheses)


def test_a16_late_deployment_evidence_downgrades_regression_hypothesis(tmp_path):
    state, store, gateway = _case(
        tmp_path,
        {
            "logs": [
                {
                    "message": "service failed; investigate possible deployment regression",
                    "severity": "error",
                }
            ],
            "repository": [
                {
                    "commit": "release-2",
                    "message": "deployment completed",
                    "files": ["service.py"],
                    "timestamp": "2026-04-01T11:02:00Z",
                }
            ],
            "configuration": [{"version": "v1", "environment": "test", "settings": {"workers": 4}}],
        },
    )
    _read(state, gateway, "logs")
    _start_simulated(state, gateway)
    initial = _initial_plan(state, store, gateway)
    provider = EvidenceDrivenProvider()

    result = investigate(
        state, store, gateway, initial, limits=Limits(iterations=2), provider=provider
    )

    assert result.steps and result.steps[0].tool == "audit_repository"
    repository_evidence = next(
        row for row in provider.contexts[-1].evidence if row.source == "audit_repository"
    )
    assert repository_evidence.event_time > provider.contexts[-1].signal["timestamp"]
    revised = next(
        item for item in result.active_hypotheses if "unverified mechanism" in item.description
    )
    assert revised.status == HypothesisStatus.INCONCLUSIVE
    assert repository_evidence.evidence_id in revised.contextual_evidence_ids
    assert any(event.revisions for event in result.reasoning_events)
    assert not any(item.status == HypothesisStatus.SUPPORTED for item in result.active_hypotheses)


def test_a17_unavailable_source_replans_to_an_authorized_useful_alternative(tmp_path):
    state, store, gateway = _case(
        tmp_path,
        {
            "logs": [
                {
                    "message": "schema contract query error requires investigation",
                    "severity": "error",
                }
            ],
            "schema": None,
            "cloud": [
                {
                    "kind": "availability",
                    "service": "warehouse",
                    "status": "unavailable",
                    "message": "synthetic service observation",
                }
            ],
        },
    )
    _read(state, gateway, "logs")
    _start_simulated(state, gateway)
    initial = _initial_plan(state, store, gateway)

    result = investigate(
        state,
        store,
        gateway,
        initial,
        limits=Limits(iterations=2),
        provider=EvidenceDrivenProvider(),
    )

    assert [step.tool.removeprefix("audit_") for step in result.steps] == ["schema", "cloud"]
    assert [step.status.value for step in result.steps] == ["failed", "succeeded"]
    assert result.steps[0].evidence == ()
    assert result.steps[1].evidence
    assert result.usage.tool_calls == 3  # one initial log plus failed and successful reads
    assert result.usage.iterations == 2
    assert result.reason in {"budget_exhausted", "low_value"}
    assert result.reasoning_events[1].status == "succeeded"


def test_a17_offline_mode_replans_after_an_unavailable_source(tmp_path):
    state, store, gateway = _case(
        tmp_path,
        {
            "logs": [
                {
                    "message": "SQL syntax error in transformation query",
                    "severity": "error",
                }
            ],
            "schema": None,
            "pipelines": None,
            "repository": [
                {
                    "commit": "revision-z",
                    "message": "transformation change",
                    "files": ["transform.sql"],
                }
            ],
        },
    )
    _read(state, gateway, "logs")
    initial = _initial_plan(state, store, gateway)

    result = investigate(state, store, gateway, initial, limits=Limits(iterations=2))

    assert [step.tool.removeprefix("audit_") for step in result.steps] == [
        "pipelines",
        "repository",
    ]
    assert [step.status.value for step in result.steps] == ["failed", "succeeded"]
    assert result.usage.tool_calls == 3
    assert result.reason != "sources_unavailable"


@pytest.mark.parametrize("empty", [False, True])
def test_a17_empty_and_unavailable_sources_are_distinct_and_bounded(tmp_path, empty):
    exports = {
        "logs": [{"message": "schema contract query failed", "severity": "error"}],
        "schema": [] if empty else None,
        "cloud": [{"kind": "availability", "service": "warehouse", "status": "available"}],
    }
    state, store, gateway = _case(tmp_path, exports)
    _read(state, gateway, "logs")
    _start_simulated(state, gateway)
    result = investigate(
        state,
        store,
        gateway,
        _initial_plan(state, store, gateway),
        limits=Limits(iterations=2),
        provider=EvidenceDrivenProvider(),
    )
    first, second = result.steps
    assert first.tool == "audit_schema" and second.tool == "audit_cloud"
    assert first.status.value == ("succeeded" if empty else "failed")
    assert (not first.evidence) and bool(second.evidence)
    assert second.status.value == "succeeded"


def test_a17_no_alternative_terminates_inconclusively_without_repeating(tmp_path):
    state, store, gateway = _case(
        tmp_path,
        {
            "logs": [{"message": "schema contract query failed", "severity": "error"}],
            "schema": None,
        },
    )
    _read(state, gateway, "logs")
    _start_simulated(state, gateway)
    result = investigate(
        state,
        store,
        gateway,
        _initial_plan(state, store, gateway),
        limits=Limits(iterations=4),
        provider=EvidenceDrivenProvider(),
    )
    assert [step.tool for step in result.steps] == ["audit_schema"]
    assert result.steps[0].status.value == "failed"
    assert result.reason == "sources_unavailable"
    assert result.outcome == "uncertain"


@pytest.mark.parametrize("failure", ["timeout", "temporary_failure"])
def test_a17_timed_out_or_temporarily_failed_source_replans(tmp_path, failure):
    import time

    from app.tools.registry import ScopedReader

    state, store, gateway = _case(
        tmp_path,
        {
            "logs": [{"message": "schema contract query failed", "severity": "error"}],
            "schema": [
                {
                    "dataset": "ops",
                    "table": "routes",
                    "version": "v1",
                    "columns": [{"name": "route_id", "type": "string", "nullable": False}],
                }
            ],
            "cloud": [{"kind": "availability", "service": "warehouse", "status": "available"}],
        },
    )
    _read(state, gateway, "logs")
    spec, reader = next(
        value for value in gateway._entries.values() if value[0].operation == "schema"
    )

    def slow_read(resource, parameters, context):
        if failure == "timeout":
            time.sleep(0.04)
        else:
            raise SourceError("source_unavailable")
        return reader.read(resource, parameters, context)

    gateway._entries[spec.tool_name] = (
        spec.model_copy(update={"timeout": 0.01 if failure == "timeout" else 3.0}),
        ScopedReader(slow_read),
    )
    _start_simulated(state, gateway)
    result = investigate(
        state,
        store,
        gateway,
        _initial_plan(state, store, gateway),
        limits=Limits(iterations=2),
        provider=EvidenceDrivenProvider(),
    )

    assert [step.tool for step in result.steps] == ["audit_schema", "audit_cloud"]
    assert [step.status.value for step in result.steps] == [
        "timed_out" if failure == "timeout" else "failed",
        "succeeded",
    ]
    assert result.usage.tool_calls == 3


def test_a17_missing_optional_source_is_not_selected_and_scope_denial_is_audited(tmp_path):
    state, store, gateway = _case(
        tmp_path,
        {
            "logs": [{"message": "schema contract query failed", "severity": "error"}],
            "cloud": [{"kind": "availability", "service": "warehouse", "status": "available"}],
        },
    )
    _read(state, gateway, "logs")
    _start_simulated(state, gateway)
    initial = _initial_plan(state, store, gateway)
    provider = EvidenceDrivenProvider()
    result = investigate(
        state,
        store,
        gateway,
        initial,
        limits=Limits(iterations=1),
        provider=provider,
    )
    assert result.steps and result.steps[0].tool == "audit_cloud"
    assert all(action.operation != "schema" for action in provider.contexts[0].eligible_actions)
    assert "warehouse" not in result.active_hypotheses[0].test_sources

    # A forged action ID never reaches Gateway, including an out-of-scope target.
    calls_before = len(state.tool_calls)
    second_state, second_store, second_gateway = _case(
        tmp_path,
        {"logs": [{"message": "query failed", "severity": "error"}], "schema": []},
        name="scope-denial",
    )
    _read(second_state, second_gateway, "logs")
    _start_simulated(second_state, second_gateway)
    second_plan = _initial_plan(second_state, second_store, second_gateway)

    def out_of_scope(context, _model, _call):
        valid = _provider_output(context)
        return valid.model_copy(update={"ranked_action_ids": (uuid4(),)})

    denied = investigate(
        second_state,
        second_store,
        second_gateway,
        second_plan,
        provider=OutputProvider(out_of_scope),
    )
    assert denied.reason == "invalid_model_response"
    assert len(second_state.tool_calls) == 1
    assert len(state.tool_calls) == calls_before


def test_a25_pair_schema_versus_authorization_selects_distinct_reads(tmp_path):
    worlds = (
        ("schema contract incompatible", "schema"),
        ("authorization permission denied 403", "configuration"),
    )
    actual = []
    for index, (message, expected) in enumerate(worlds):
        state, store, gateway = _case(
            tmp_path,
            {
                "logs": [{"message": message, "severity": "error", "error_code": "400"}],
                "schema": [
                    {
                        "dataset": "ops",
                        "table": "routes",
                        "version": "v1",
                        "columns": [{"name": "route_id", "type": "string", "nullable": False}],
                    }
                ],
                "configuration": [
                    {"version": "v1", "environment": "test", "settings": {"policy": "deny"}}
                ],
            },
            name=f"schema-auth-{index}",
        )
        _read(state, gateway, "logs")
        _start_simulated(state, gateway)
        provider = EvidenceDrivenProvider()
        result = investigate(
            state,
            store,
            gateway,
            _initial_plan(state, store, gateway),
            limits=Limits(iterations=1),
            provider=provider,
        )
        assert result.steps[0].status.value == "succeeded"
        actual.append(state.tool_calls[-1].operation)
        assert actual[-1] == expected
    assert actual == ["schema", "configuration"]


def test_a25_pair_recovery_versus_upstream_failure_changes_investigation_source(tmp_path):
    worlds = (
        (
            "pipeline retry recovered after transient failure",
            "pipelines",
            [
                {
                    "pipeline": "routes",
                    "run": "r1",
                    "status": "failed",
                    "timestamp": "2026-04-01T11:00:00Z",
                },
                {
                    "pipeline": "routes",
                    "run": "r1",
                    "status": "success",
                    "timestamp": "2026-04-01T11:02:00Z",
                },
            ],
        ),
        (
            "upstream dependency task remains failed",
            "dependencies",
            [{"resource": "source-feed", "target": "coldchain", "relationship": "data_flow"}],
        ),
    )
    actual = []
    for index, (message, expected, _) in enumerate(worlds):
        exports = {
            "logs": [{"message": message, "severity": "error"}],
            "pipelines": [
                {"pipeline": "routes", "run": "r1", "status": "success", "message": "recovered"}
            ],
            "dependencies": [
                {"resource": "source-feed", "target": "coldchain", "relationship": "data_flow"}
            ],
        }
        if expected == "pipelines":
            exports["pipelines"] = worlds[index][2]
        state, store, gateway = _case(
            tmp_path, exports, name=f"recovery-upstream-{index}", others=("source-feed",)
        )
        _read(state, gateway, "logs")
        _start_simulated(state, gateway)
        result = investigate(
            state,
            store,
            gateway,
            _initial_plan(state, store, gateway),
            limits=Limits(iterations=1),
            provider=EvidenceDrivenProvider(),
        )
        assert result.steps[0].status.value == "succeeded"
        actual.append(state.tool_calls[-1].operation)
        assert actual[-1] == expected
    assert actual == ["pipelines", "dependencies"]


def test_a25_pair_temporal_order_changes_follow_up_after_configuration_read(tmp_path):
    actual_followups = []
    for index, (change_time, expected) in enumerate(
        (("2026-04-01T10:59:00Z", "repository"), ("2026-04-01T11:01:00Z", "cloud"))
    ):
        state, store, gateway = _case(
            tmp_path,
            {
                "logs": [
                    {"message": "configuration change needs temporal review", "severity": "error"}
                ],
                "configuration": [
                    {
                        "version": "v2",
                        "environment": "test",
                        "settings": {"workers": 4},
                        "timestamp": change_time,
                    }
                ],
                "repository": [
                    {
                        "commit": "deploy-2",
                        "message": "deployment observation",
                        "files": ["service.py"],
                    }
                ],
                "cloud": [{"kind": "availability", "service": "warehouse", "status": "available"}],
            },
            name=f"temporal-{index}",
        )
        _read(state, gateway, "logs")
        _start_simulated(state, gateway)
        result = investigate(
            state,
            store,
            gateway,
            _initial_plan(state, store, gateway),
            limits=Limits(iterations=2),
            provider=EvidenceDrivenProvider(),
        )
        ops = [
            next(call.operation for call in state.tool_calls if call.tool_call_id == step.call_id)
            for step in result.steps
        ]
        assert result.steps[0].tool == "audit_configuration"
        actual_followups.append(ops[1])
        assert ops[1] == expected
    assert actual_followups == ["repository", "cloud"]


@pytest.mark.parametrize(
    "edges,expected_upstream",
    [
        (
            [
                {"resource": "shared-feed", "target": "coldchain", "relationship": "data_flow"},
                {"resource": "shared-feed", "target": "billing", "relationship": "data_flow"},
            ],
            "shared-feed",
        ),
        (
            [
                {"resource": "route-feed", "target": "coldchain", "relationship": "data_flow"},
                {"resource": "billing-feed", "target": "billing", "relationship": "data_flow"},
            ],
            "route-feed",
        ),
    ],
)
def test_a25_pair_shared_and_independent_dependencies_select_relevant_upstream(
    tmp_path, edges, expected_upstream
):
    resources = tuple(sorted({"coldchain", "billing", *(edge["resource"] for edge in edges)}))
    state, store, gateway = _case(
        tmp_path,
        {"dependencies": edges, "logs": [{"message": "downstream delay", "severity": "error"}]},
        resource="coldchain",
        others=tuple(resource for resource in resources if resource != "coldchain"),
    )
    _read(state, gateway, "dependencies", "coldchain")
    _read(state, gateway, "dependencies", "billing")
    _start_simulated(state, gateway)
    result = investigate(
        state,
        store,
        gateway,
        _initial_plan(state, store, gateway),
        limits=Limits(iterations=1),
        provider=SimulatedReasoningProvider(),
    )
    assert result.steps and result.steps[0].tool == "audit_dependencies"
    assert state.tool_calls[-1].resource_id == expected_upstream
    assert state.tool_calls[-1].execution_status.value == "succeeded"


def test_a25_pair_new_contradiction_changes_next_action(tmp_path):
    next_actions = []
    revisions = []
    for index, statuses in enumerate((("failed", "failed"), ("failed", "success"))):
        rows = [
            {"pipeline": "routes", "run": "r1", "status": status, "timestamp": timestamp}
            for status, timestamp in zip(
                statuses,
                ("2026-04-01T11:00:00Z", "2026-04-01T11:02:00Z"),
                strict=True,
            )
        ]
        state, store, gateway = _case(
            tmp_path,
            {
                "logs": [
                    {"message": "pipeline failure requires investigation", "severity": "error"}
                ],
                "pipelines": rows,
                "configuration": [
                    {"version": "v1", "environment": "test", "settings": {"policy": "unchanged"}}
                ],
                "cloud": [{"kind": "availability", "service": "warehouse", "status": "available"}],
            },
            name=f"contradiction-pair-{index}",
        )
        _read(state, gateway, "logs")
        _start_simulated(state, gateway)
        provider = EvidenceDrivenProvider()
        result = investigate(
            state,
            store,
            gateway,
            _initial_plan(state, store, gateway),
            limits=Limits(iterations=2),
            provider=provider,
        )
        assert result.steps[0].tool == "audit_pipelines"
        next_actions.append(
            next(
                call.operation
                for call in state.tool_calls
                if call.tool_call_id == result.steps[1].call_id
            )
            if len(result.steps) > 1
            else None
        )
        revisions.append(tuple(record.revisions for record in result.reasoning_events))
        if statuses[-1] == "success":
            assert any(record.revisions for record in result.reasoning_events)
            assert any(
                revision.contradictory_evidence_ids
                for record in result.reasoning_events
                for revision in record.revisions
            )
    assert next_actions[0] != next_actions[1]
    assert any(revisions[1])


def test_a25_pair_source_availability_selects_success_or_alternative(tmp_path):
    paths = []
    for index, schema_rows in enumerate(
        (
            [
                {
                    "dataset": "ops",
                    "table": "routes",
                    "version": "v1",
                    "contract": "compatible",
                    "columns": [{"name": "id", "type": "string", "nullable": False}],
                }
            ],
            None,
        )
    ):
        state, store, gateway = _case(
            tmp_path,
            {
                "logs": [{"message": "schema contract query failed", "severity": "error"}],
                "schema": schema_rows,
                "cloud": [{"kind": "availability", "service": "warehouse", "status": "available"}],
                "pipelines": [{"pipeline": "routes", "run": "r1", "status": "failed"}],
            },
            name=f"availability-pair-{index}",
        )
        _read(state, gateway, "logs")
        _start_simulated(state, gateway)
        result = investigate(
            state,
            store,
            gateway,
            _initial_plan(state, store, gateway),
            limits=Limits(iterations=2),
            provider=EvidenceDrivenProvider(),
        )
        paths.append([(step.tool, step.status.value) for step in result.steps])
        assert result.steps[0].tool == "audit_schema"
        assert result.steps[0].status.value == (
            "succeeded" if schema_rows is not None else "failed"
        )
        assert len(result.steps) == 2
        assert result.steps[1].status.value == "succeeded"
    assert paths[0][1][0] != paths[1][1][0]


def test_a17_unavailable_upstream_source_falls_back_within_authorized_scope(tmp_path):
    state, store, gateway = _case(
        tmp_path,
        {
            "logs": [{"message": "upstream source needs inspection", "severity": "error"}],
            "dependencies": [
                {"resource": "route-feed", "target": "coldchain", "relationship": "data_flow"}
            ],
            "schema": None,
            "cloud": [{"kind": "availability", "service": "warehouse", "status": "available"}],
        },
        others=("route-feed",),
    )
    _read(state, gateway, "logs")
    _read(state, gateway, "dependencies", "coldchain")
    _read(state, gateway, "dependencies", "route-feed")
    spec, reader = next(
        value for value in gateway._entries.values() if value[0].operation == "schema"
    )
    gateway._entries[spec.tool_name] = (
        spec.model_copy(update={"allowed_resource_patterns": ("route-feed",)}),
        reader,
    )
    _start_simulated(state, gateway)
    initial = _initial_plan(state, store, gateway)

    def upstream_probe(context, _model, _call):
        operation, resource = ("schema", "route-feed") if _call == 1 else ("cloud", "coldchain")
        selected = next(
            (
                item
                for item in context.eligible_actions
                if item.operation == operation and item.resource == resource
            ),
            None,
        )
        assert selected, [(item.operation, item.resource) for item in context.eligible_actions]
        proposal = _base_proposal(context)
        output = _provider_output(context, proposals=(proposal,))
        return output.model_copy(update={"ranked_action_ids": (selected.action_id,)})

    provider = OutputProvider(upstream_probe)
    result = investigate(
        state,
        store,
        gateway,
        initial,
        limits=Limits(iterations=2),
        provider=provider,
    )
    assert [step.tool for step in result.steps] == ["audit_schema", "audit_cloud"], (
        [(step.tool, step.status.value, step.action_id) for step in result.steps],
        [
            (event.status, event.selected_action_id, event.summary)
            for event in result.reasoning_events
        ],
        [
            [(item.operation, item.resource, item.action_id) for item in context.eligible_actions]
            for context in provider.contexts
        ],
    )
    assert [call.resource_id for call in state.tool_calls[-2:]] == ["route-feed", "coldchain"]
    assert [step.status.value for step in result.steps] == ["failed", "succeeded"]


def test_a37_mock_http_schema_transport_runs_inside_controller_and_offline_stays_offline(tmp_path):
    from pydantic import SecretStr

    class ControllerHttpProvider(OpenAICompatibleProvider):
        def __init__(self):
            super().__init__(
                model_id="synthetic-http-model",
                base_url="https://provider.invalid/v1",
                api_key=SecretStr("synthetic-key-never-sent"),
                response_mode="json_schema",
            )
            self.request_body = None
            self.called = False

        def _post(self, body, timeout):
            self.called = True
            self.request_body = json.loads(body)
            context = ReasoningContext.model_validate_json(
                self.request_body["messages"][1]["content"]
            )
            selected = next(
                item for item in context.eligible_actions if item.operation == "pipelines"
            )
            proposal = HypothesisProposal(
                description="A pipeline operation may explain the observed signal.",
                failure_domain=FailureDomain.DATA_PIPELINE,
                affected_resource=context.signal["resource_id"],
                originating_resource=None,
                supporting_evidence_ids=(),
                contradictory_evidence_ids=(),
                contextual_evidence_ids=(),
                test_sources=("pipelines",),
                testable_predictions=("A pipeline read may show a failed run.",),
                missing_evidence=("Execution record",),
                rationale="Provisional test only.",
            )
            output = ReasoningResponse(
                proposals=(proposal,),
                revisions=(),
                ranked_action_ids=(selected.action_id,),
                decision_summary="Prioritized a supplied pipeline action.",
                uncertainty="No causal verification claimed.",
                recommend_continue=True,
            )
            return json.dumps(
                {
                    "model": "synthetic-http-model-v2",
                    "choices": [
                        {
                            "finish_reason": "stop",
                            "message": {"content": output.model_dump_json()},
                        }
                    ],
                    "usage": {"prompt_tokens": 17, "completion_tokens": 9},
                }
            ).encode()

    state, store, gateway = _case(
        tmp_path,
        {
            "logs": [{"message": "pipeline failure requires review", "severity": "error"}],
            "pipelines": [{"pipeline": "routes", "run": "r1", "status": "failed"}],
        },
    )
    gateway._state_settings = Settings(
        _env_file=None,
        reasoning_mode="ai_assisted",
        model_provider="openai_compatible",
        model_identifier="synthetic-http-model",
        model_api_key=SecretStr("synthetic-key-never-sent"),
    )
    provider = ControllerHttpProvider()
    result = investigate(
        state,
        store,
        gateway,
        _initial_plan(state, store, gateway),
        limits=Limits(iterations=1),
        provider=provider,
    )
    assert provider.called
    assert provider.request_body["response_format"]["type"] == "json_schema"
    assert provider.request_body["response_format"]["json_schema"]["strict"] is True
    assert result.reasoning_events[0].status == "succeeded"
    assert result.reasoning_events[0].usage_measurement == "provider_reported"
    assert result.usage.token_usage == 26
    assert result.steps and result.steps[0].status.value == "succeeded"

    offline_state, offline_store, offline_gateway = _case(
        tmp_path,
        {"logs": [{"message": "pipeline failure", "severity": "error"}], "pipelines": []},
        name="offline",
    )
    offline_gateway._state_settings = Settings(
        _env_file=None, reasoning_mode="offline_deterministic"
    )
    offline_provider = ControllerHttpProvider()
    investigate(
        offline_state,
        offline_store,
        offline_gateway,
        _initial_plan(offline_state, offline_store, offline_gateway),
        limits=Limits(iterations=1),
        provider=offline_provider,
    )
    assert not offline_provider.called


def test_a17_offline_timed_out_source_replans_to_an_available_alternative(tmp_path):
    import time

    from app.tools.registry import ScopedReader

    state, store, gateway = _case(
        tmp_path,
        {
            "logs": [{"message": "unknown column route_id in schema", "severity": "error"}],
            "schema": [
                {
                    "dataset": "ops",
                    "table": "routes",
                    "version": "v1",
                    "columns": [{"name": "route_id", "type": "string", "nullable": False}],
                }
            ],
            "repository": [
                {"commit": "rev-43", "files": ["routes.sql"], "message": "Route contract update"}
            ],
        },
    )
    _read(state, gateway, "logs")
    initial = _initial_plan(state, store, gateway)
    assert len(initial.actions) >= 2
    first, alternative = initial.actions[:2]
    spec, reader = gateway._entries[first.request.tool_id]

    def slow_read(resource, parameters, context):
        time.sleep(0.04)
        return reader.read(resource, parameters, context)

    gateway._entries[spec.tool_name] = (
        spec.model_copy(update={"timeout": 0.01}),
        ScopedReader(slow_read),
    )
    result = investigate(
        state,
        store,
        gateway,
        initial,
        limits=Limits(iterations=2),
    )

    assert [step.tool for step in result.steps] == [
        first.request.tool_id,
        alternative.request.tool_id,
    ]
    assert [step.status.value for step in result.steps] == ["timed_out", "succeeded"]
    assert result.reason == "low_value"
    assert result.outcome == "uncertain"
    assert result.usage.tool_calls == 3
