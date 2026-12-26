"""Run the independently labelled unfamiliar-resource regression set."""

from __future__ import annotations

import json
from pathlib import Path

from evaluation.level1_benchmark import run

ROOT = Path(__file__).resolve().parent


def main() -> None:
    result = run(ROOT, "adversarial25-unfamiliar")
    output = ROOT / "results.json"
    output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result["metrics"], indent=2))
    print(f"Full per-case results: {output}")


if __name__ == "__main__":
    main()
