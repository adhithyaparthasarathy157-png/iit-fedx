"""One-command offline and simulated integrated Block A investigations."""

from pathlib import Path
from tempfile import TemporaryDirectory

from app.assessment.engine import assess
from app.assessment.models import Policy
from app.config import Settings
from app.demo_diagnosis import prepare
from app.hypotheses.context import build_context
from app.hypotheses.planner import plan
from app.workflow.controller import investigate
from app.workflow.discovery import discover_initial


def run_case(root: Path, mode: str, exports: dict[str, list[dict[str, object]]]):
    root.mkdir(parents=True)
    context = prepare(root, exports, [], resource="coldchain", others=["route-feed"])
    state, store, gateway = context
    settings = Settings(_env_file=None, reasoning_mode=mode)
    gateway._state_settings = settings
    policy = Policy(as_of="2026-04-01T11:03:00Z", window_seconds=900)
    initial_reads = discover_initial(state, store, gateway, policy, max_reads=1)
    initial = plan(state, store, gateway, policy, assess(state, store, policy))
    selected_context = build_context(state, store, gateway, initial)
    checkpoint = investigate(state, store, gateway, initial)
    print(f"\nmode={checkpoint.reasoning_mode} signal={state.original_signal.signal_id}")
    print(f"authorized sources={[row['tool_id'] for row in gateway.source_descriptions()]}")
    print(f"autonomous initial reads={initial_reads}")
    print(f"initial evidence={[str(row.evidence_id) for row in state.evidence_references]}")
    print(f"initial assessment={initial.assessment.incident_status.value}")
    print(f"hypotheses={[row.description for row in initial.candidates]}")
    print(f"sanitized observations={[item.content for item in selected_context.evidence]}")
    print(
        "context links="
        + str(
            [
                (item.operation, item.timeline_evidence_ids, item.dependency_evidence_ids)
                for item in selected_context.eligible_actions
            ]
        )
    )
    for step in checkpoint.steps:
        print(
            f"selected={step.tool} action={step.action_id} method={step.selection_method} "
            f"evidence={[str(item) for item in step.evidence]} rationale={step.selection_summary}"
        )
        if step.changed:
            print(f"hypothesis state changed after {step.tool}")
    print(
        "reasoning events="
        + str([(event.status, event.summary) for event in checkpoint.reasoning_events])
    )
    print(
        f"stop={checkpoint.reason} tool_calls={checkpoint.usage.tool_calls} "
        f"model_calls={checkpoint.usage.model_calls} tokens={checkpoint.usage.token_usage}+"
        f"{checkpoint.usage.estimated_token_usage} estimated"
    )
    return checkpoint


def demo(root: Path):
    base = {
        "logs": [{"message": "pipeline route-feed publish failed after upstream timeout"}],
        "pipelines": [
            {"pipeline": "route-feed", "run": "r-1", "task": "publish", "status": "failed"}
        ],
        "dependencies": [
            {"target": "coldchain", "relationship": "data_flow", "provider": "route-feed"}
        ],
        "quality": [{"check": "temperature", "outcome": "failed", "observed": 99}],
        "schema": [
            {
                "dataset": "operations",
                "table": "routes",
                "version": "v1",
                "columns": [{"name": "id", "type": "string", "nullable": False}],
            }
        ],
        "cloud": [],
        "configuration": [],
    }
    first = run_case(root / "offline", "offline_deterministic", base)
    simulated = run_case(root / "simulated", "simulated_ai", base)
    paired = dict(base)
    paired["logs"] = [{"message": "schema contract changed; consumer rejected a new field"}]
    paired["pipelines"] = []
    alternate = run_case(root / "alternate", "simulated_ai", paired)
    print(
        "\npaired path comparison: "
        f"same alert; simulated steps={[s.tool for s in simulated.steps]} vs "
        f"{[s.tool for s in alternate.steps]}"
    )
    return first, simulated, alternate


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        demo(Path(directory))
