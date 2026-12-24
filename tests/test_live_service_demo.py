from app.demo_live_service import demo


def test_live_loopback_service_is_read_only_and_evidence_backed():
    report = demo()
    assert report.diagnosis.resolution == "supported"
    assert report.diagnosis.prerequisite_event is not None
    assert report.diagnosis.blocked_event is not None
    assert len(report.evidence_references) == 2
    assert report.execution.usage.tool_calls == 1
    assert report.execution.usage.model_calls == 0
    assert report.missing_evidence == ["Underlying reason for prerequisite failure is unknown."]
