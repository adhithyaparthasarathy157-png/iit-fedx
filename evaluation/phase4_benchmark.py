"""Score the separately authored 17-case Phase 4 synthetic evaluation."""

import json
from pathlib import Path

from evaluation.level1_benchmark import run

if __name__ == "__main__":
    result = run(Path(__file__).parent / "phase4", "phase4-unfamiliar-17")
    print(json.dumps(result, indent=2))
