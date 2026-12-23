"""Run bounded, offline investigation over temporary billing exports."""

from pathlib import Path
from tempfile import TemporaryDirectory

from app.demo_planning import scenario
from app.hypotheses.planner import plan
from app.workflow.controller import investigate


def demo(root: Path):
    columns = [
        dict(
            dataset="billing",
            table="items",
            version=name,
            timestamp=f"2026-04-01T10:{minute}:00Z",
            columns=[dict(name=name, type="int", nullable=False)],
        )
        for minute, name in [(55, "amount"), (59, "total")]
    ]
    exports = {
        "quality": [dict(check="sum", observed=0, outcome="failed")],
        "pipelines": [dict(pipeline="invoice", run="day", status="failed")],
        "schema": columns,
        "repository": [],
    }
    ctx = scenario(root, exports, ["quality"], "billing")
    state, store, gateway = ctx[:3]
    initial = plan(*ctx)
    result = investigate(state, store, gateway, initial)
    print("Initial", [h.proposed_failure_domain.value for h in initial.candidates])
    for step in result.steps:
        snapshot = store.get_plan(result.investigation_id, step.to_plan)
        print(
            step.tool,
            step.status,
            len(step.evidence),
            [h.proposed_failure_domain.value for h in snapshot.candidates],
        )
    print(result.outcome, result.reason, result.usage.model_dump())
    return result


if __name__ == "__main__":
    with TemporaryDirectory() as folder:
        demo(Path(folder))
