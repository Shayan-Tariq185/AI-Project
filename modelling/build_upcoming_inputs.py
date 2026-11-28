"""Create upcoming-race feature files only from pre-race session evidence."""
import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from openf1_prototype import Client, build, stage_tables


ROOT = Path(__file__).resolve().parent


def append_verification_log(entry):
    path = ROOT / "data" / "VERIFICATION_LOG.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as stream:
        stream.write("\n\n")
        stream.write("## Upcoming race event\n\n")
        for key, value in entry.items():
            stream.write(f"- `{key}`: {value}\n")


def build_upcoming(country, year=2026, offline=False, root=ROOT):
    root = Path(root)
    output = root / "data" / "upcoming"
    output.mkdir(parents=True, exist_ok=True)
    client_dir = root / "data" / f"{year}_{country.lower().replace(' ', '_')}" / "raw"
    client = Client(client_dir, offline=offline)
    data, report = build(client, year, country)
    timestamp = datetime.now(timezone.utc).isoformat()
    if data is None:
        entry = {
            "timestamp_utc": timestamp,
            "country": country,
            "year": year,
            "status": "data unavailable",
            "sources": [call["url"] for call in client.calls if "url" in call],
            "blocking": report.get("blocking", []),
        }
        append_verification_log(entry)
        return {"status": "not_available", "entry": entry}

    tables = stage_tables(data)
    race_slug = f"{year}_{country.lower().replace(' ', '_')}"
    quali = tables["post_qualifying"].copy()
    grid = tables["post_grid"].copy()
    quali.to_csv(output / f"{race_slug}_post_quali.csv", index=False)
    grid.to_csv(output / f"{race_slug}_post_grid.csv", index=False)

    log = {
        "timestamp_utc": timestamp,
        "race_id": report["race_id"],
        "status": "draft_pre_race_inputs",
        "post_quali_file": str(output / f"{race_slug}_post_quali.csv"),
        "post_grid_file": str(output / f"{race_slug}_post_grid.csv"),
        "grid_verified": False,
        "sources": [call["url"] for call in client.calls if "url" in call],
    }
    append_verification_log(log)
    (output / f"{race_slug}_source_log.json").write_text(json.dumps(log, indent=2), encoding="utf-8")
    return {"status": "draft_created", "entry": log}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--country", required=True)
    parser.add_argument("--year", type=int, default=2026)
    parser.add_argument("--offline", action="store_true")
    args = parser.parse_args()
    print(json.dumps(build_upcoming(args.country, args.year, args.offline), indent=2))


if __name__ == "__main__":
    main()
