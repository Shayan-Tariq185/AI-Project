"""Write a labeled documentary replay from the frozen test ledger."""
from pathlib import Path
import argparse
import json

from f1_dashboard.event_sources import canonical, digest, publish


def make_replay(directory: Path, event: str):
    supplemental_path = directory / "SUPPLEMENTAL_EVALUATION.json"
    supplemental = supplemental_path.read_bytes()
    stages = json.loads(supplemental)
    return {"schema": "apex-retrospective-example-v1", "scope": "historical-held-out-replay",
            "prospective": False, "event": event,
            "why": "A future race can only be saved after verified qualifying data and before race start.",
            "supporting_sha256": digest(supplemental),
            "stages": {stage: stages[stage]["per_race"][event]
                       for stage in ("post_qualifying", "post_grid")}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--event", default="2024-qatar")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    record = make_replay(Path(__file__).resolve().parent, args.event)
    if args.output:
        publish(args.output, canonical(record) + b"\n")
    else:
        print(json.dumps(record, indent=2))
