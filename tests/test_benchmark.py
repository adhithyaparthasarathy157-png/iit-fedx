"""Score integrity, isolation and repeated offline runs."""

import json

import pytest
from pydantic import ValidationError

from evaluation.benchmark import ROOT, Answer, Input, load, run, scores


def test_inputs_are_disjoint():
    inputs = load("observations.jsonl", Input)
    labels = load("answers.jsonl", Answer)
    assert set(inputs) == set(labels)
    assert {r.split for r in inputs.values()} == {"development", "validation", "held_out"}
    assert len({json.dumps(row.exports, sort_keys=True) for row in inputs.values()}) == len(inputs)
    for key, row in inputs.items():
        names = [item["id"] for rows in row.exports.values() for item in rows or []]
        assert len(names) == len(set(names)) and set(labels[key].cause) <= set(names)
        with pytest.raises(ValidationError):
            Input.model_validate({**row.model_dump(), "expected": labels[key].model_dump()})


def test_wrong_direction_and_missing_evidence_are_penalized():
    saved = json.loads((ROOT / "results.json").read_text())
    labels = load("answers.jsonl", Answer)
    key = next(key for key, label in labels.items() if label.cause)
    wrong = saved["results"][key]
    wrong["cause"].reverse()
    wrong["citations"] = [["absent"]]
    metrics = scores({key: wrong}, labels)
    assert metrics["cause"] == [0, 1] and metrics["unsupported"] == [1, 1]
    assert metrics["citations"] == [0, 1]


def test_autonomous_offline_repeatability_and_resource_limits():
    measured = run()
    assert measured["provider"] is None
    for result in measured["results"].values():
        assert result["repeated"] and result["bounded"]
        assert result["model_calls"] == 0
        assert len(result["actions"]) == len(set(result["actions"]))
        assert result["calls"] <= measured["limits"]["total_calls"]
        assert result["facts"] <= measured["limits"]["records"]
        assert all(set(c) <= set(result["evidence"]) for c in result["citations"])
    # This run has no case-specific starting reads, unlike the retained v1 baseline.
    historical = json.loads((ROOT / "results.json").read_text())
    assert historical["dataset"] == "v1"
    assert len(historical["results"]) == 24
    assert len(measured["results"]) == len(historical["results"])
    assert measured["scores"]["overall"]["bounded"] == [24, 24]
