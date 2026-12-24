"""Single-signal offline demonstration with autonomous source selection."""

from pathlib import Path
from tempfile import TemporaryDirectory

from app.demo_diagnosis import finish, prepare


def demo(folder: Path):
    exports = {
        "pipelines": [
            {
                "pipeline": "route-load",
                "run": "run-2026-04-01",
                "task": "extract",
                "status": "failed",
            },
            {
                "pipeline": "route-load",
                "run": "run-2026-04-01",
                "task": "publish",
                "upstream": ["extract"],
                "status": "upstream_failed",
                "timestamp": "2026-04-01T11:01:00Z",
            },
        ],
        "logs": [],
        "metrics": [],
        "dependencies": [],
    }
    context = prepare(
        folder,
        exports,
        [],
        resource="route-load",
    )
    report = finish(context)
    state, _, _ = context
    print("signal", state.original_signal.signal_id)
    print("initial reads", [call.operation for call in state.tool_calls])
    print("termination", report.execution.reason)
    print("diagnosis", report.diagnosis.resolution)
    print("root cause", report.diagnosis.root_cause_description)
    print(
        "citations",
        [
            str(ref.evidence_id)
            for claim in report.diagnosis.causal_claims
            for ref in claim.supporting_evidence
        ],
    )
    print("tool calls", report.execution.usage.tool_calls)
    print("model calls", report.execution.usage.model_calls)
    print("missing evidence", report.missing_evidence)
    return report


if __name__ == "__main__":
    with TemporaryDirectory() as directory:
        demo(Path(directory))
