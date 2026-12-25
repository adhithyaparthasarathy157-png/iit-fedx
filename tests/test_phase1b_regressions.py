from app.demo_level1 import _run
from app.workflow.diagnose import Report
from evaluation.phase1b_benchmark import run


def test_phase1b_independent_regression_set():
    result = run()
    metrics = result["metrics"]

    assert metrics["detection_agreement"] == {"correct": 10, "n": 10}
    assert metrics["exact_failure_domain"] == {"correct": 10, "n": 10}
    assert metrics["severity_agreement"] == {"correct": 10, "n": 10}
    assert metrics["primary_hypothesis"] == {"correct": 9, "n": 9}
    assert metrics["supported_root_cause"] == {"correct": 3, "n": 3}
    assert metrics["verified_causal_links"] == {"correct": 10, "n": 10}
    assert metrics["unsupported_root_diagnoses"] == 0
    assert metrics["citation_resolution"]["correct"] == metrics["citation_resolution"]["n"]
    assert metrics["bounded_investigations"] == {"correct": 10, "n": 10}

    paired_down = result["results"]["paired_provider_unavailable"]
    paired_healthy = result["results"]["paired_provider_available"]
    assert paired_down["root"] == "cloud_service"
    assert paired_healthy["root"] is None
    # Both runs read the same bounded sources; the retrieved health state must
    # change the selected explanation and causal result.
    assert paired_down["top"] == "cloud_service"
    assert paired_healthy["top"] == "api_dependency"
    assert paired_down["domains"] != paired_healthy["domains"]

    assert result["results"]["unique_unlabeled_type_transition"]["root"] == "schema_contract"
    assert result["results"]["ambiguous_unlabeled_type_transition"]["root"] is None
    assert result["results"]["recovery_after_outage"]["links"]


def test_severity_and_completion_contract_roundtrip_keeps_old_reports_readable():
    report = _run("false-alarm", "offline_deterministic")
    assert report.severity.value == "low"
    assert "healthy service observation" in report.assessment.severity_rationale
    assert report.completion_status == "complete"

    legacy = report.model_dump(mode="json")
    legacy.pop("completion_status")
    legacy["assessment"].pop("severity_rationale")
    compatible = Report.model_validate(legacy)
    assert compatible.completion_status == "unknown"
    assert "not been established" in compatible.assessment.severity_rationale
