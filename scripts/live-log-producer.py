"""Append clearly synthetic JSONL observations for the configured live demo."""

import argparse
import json
import time
from datetime import UTC, datetime
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True, help="explicit JSONL output path")
    parser.add_argument("--resource", default="hub")
    parser.add_argument("--interval", type=float, default=5.0)
    parser.add_argument("--count", type=int, default=12, help="0 runs until Ctrl+C")
    parser.add_argument("--error-every", type=int, default=4)
    args = parser.parse_args()
    if args.interval < 0.25 or not 0 <= args.count <= 100_000 or args.error_every < 1:
        parser.error("interval must be at least 0.25; count 0-100000; error-every at least 1")
    args.output.parent.mkdir(parents=True, exist_ok=True)
    index = 0
    try:
        while args.count == 0 or index < args.count:
            index += 1
            failed = index % args.error_every == 0
            event = {
                "timestamp": datetime.now(UTC).isoformat(),
                "resource": args.resource,
                "severity": "ERROR" if failed else "INFO",
                "message": "Synthetic request failure" if failed else "Synthetic request healthy",
                "correlation_id": f"demo-{index:04d}",
            }
            with args.output.open("a", encoding="utf-8") as stream:
                stream.write(json.dumps(event, separators=(",", ":")) + "\n")
                stream.flush()
            print(f"Appended synthetic event {index}: {event['severity']}")
            if args.count == 0 or index < args.count:
                time.sleep(args.interval)
    except KeyboardInterrupt:
        print("Synthetic producer stopped.")


if __name__ == "__main__":
    main()
