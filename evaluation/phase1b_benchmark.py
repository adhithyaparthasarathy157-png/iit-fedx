"""Score the focused independent Phase 1B regression set."""

from __future__ import annotations

import json
from pathlib import Path

from evaluation.level1_benchmark import _execute, _load

ROOT = Path(__file__).parent / "phase1b"


def run(root=ROOT):
    observations = _load("observations.jsonl", root)
    results = {case_id: _execute(case) for case_id, case in observations.items()}
    labels = _load("answers.jsonl", root)
    if observations.keys() != labels.keys():
        raise ValueError("observation and answer IDs differ")
    detection = sum(results[key]["status"] == labels[key]["status"] for key in results)
    domains = sum(set(results[key]["domains"]) == set(labels[key]["domains"]) for key in results)
    severity = sum(results[key]["severity"] == labels[key]["severity"] for key in results)
    primary_ids = [key for key in results if labels[key]["primary"] is not None]
    primary = sum(results[key]["top"] == labels[key]["primary"] for key in primary_ids)
    root_ids = [key for key in results if labels[key]["root"] is not None]
    roots = sum(results[key]["root"] == labels[key]["root"] for key in root_ids)
    verified_links = 0
    for key in results:
        actual = results[key]["links"]
        actual_tuples = {
            (claim[0], claim[1], claim[2], claim[3], frozenset(claim[4])) for claim in actual
        }
        expected = labels[key]["links"]
        expected_present = all(
            (
                link["role"],
                link["domain"],
                link["source"],
                link["target"],
                frozenset(link["evidence"]),
            )
            in actual_tuples
            for link in expected
        )
        no_unexpected = all(
            any(
                claim[0] == link["role"]
                and claim[1] == link["domain"]
                and claim[2] == link["source"]
                and claim[3] == link["target"]
                for link in expected
            )
            or (
                claim[0] == "proximate_failure"
                and any(
                    link["role"] == "originating_root_cause"
                    and claim[1] == link["domain"]
                    and claim[2] == link["target"]
                    and claim[3] == link["target"]
                    and set(claim[4]) <= set(link["evidence"])
                    for link in expected
                )
            )
            for claim in actual
        )
        verified_links += int(expected_present and no_unexpected)
    citation_valid = sum(result["citations"][0] for result in results.values())
    citation_total = sum(result["citations"][1] for result in results.values())
    return {
        "dataset": "phase1b-independent-10",
        "metrics": {
            "detection_agreement": {"correct": detection, "n": len(results)},
            "exact_failure_domain": {"correct": domains, "n": len(results)},
            "severity_agreement": {"correct": severity, "n": len(results)},
            "primary_hypothesis": {"correct": primary, "n": len(primary_ids)},
            "supported_root_cause": {"correct": roots, "n": len(root_ids)},
            "verified_causal_links": {"correct": verified_links, "n": len(results)},
            "unsupported_root_diagnoses": sum(
                result["root"] is not None and result["root"] != labels[key]["root"]
                for key, result in results.items()
            ),
            "citation_resolution": {"correct": citation_valid, "n": citation_total},
            "bounded_investigations": {
                "correct": sum(result["bounded"] for result in results.values()),
                "n": len(results),
            },
            "eligible_action_options": sum(
                result["eligible_action_options"] for result in results.values()
            ),
            "executed_actions": sum(result["executed_actions"] for result in results.values()),
            "decisions_changed_by_new_evidence": sum(
                result["changed"] for result in results.values()
            ),
            "model_calls": sum(result["model_calls"] for result in results.values()),
        },
        "results": results,
    }


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
