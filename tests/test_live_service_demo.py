from app.demo_live_service import demo


def test_live_loopback_service_is_read_only_and_evidence_backed():
    report = demo()
    assert report.diagnosis.resolution == "inconclusive"
    assert report.diagnosis.root_cause_description is None
    assert report.diagnosis.proximate_cause
    assert report.diagnosis.prerequisite_event is not None
    assert report.diagnosis.blocked_event is not None
    assert len(report.evidence_references) == 2
    assert report.execution.usage.tool_calls == 1
    assert report.execution.usage.model_calls == 0
    assert any("initiating cause" in item for item in report.missing_evidence)
