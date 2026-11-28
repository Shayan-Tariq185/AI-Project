"""Compare cached OpenF1 and Jolpica evidence without approving mismatches."""
import argparse
import json
from pathlib import Path

import pandas as pd

from build_training_table import ROUND_BY_RACE


ROOT = Path(__file__).resolve().parent



def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def find_jolpica(path, kind):
    folder = path / "raw" / "jolpica"
    matches = sorted(folder.glob(f"*_{kind}.json.json")) if folder.is_dir() else []
    if not matches:
        matches = sorted(folder.glob(f"*_{kind}.json")) if folder.is_dir() else []
    return read_json(matches[0]) if matches else None


def crosscheck(root=ROOT, output=None):
    root = Path(root)
    summary = []
    mismatches = []
    for race_dir in sorted((root / "data").glob("2024_*")):
        report_path = next(
            (path for path in (
                race_dir / "quality_report.json",
                race_dir / "offline_quality_report.json",
                race_dir / "report.json",
                race_dir / "offline_report.json",
            ) if path.is_file()),
            None,
        )
        if report_path is None:
            continue
        report = read_json(report_path)
        race_id = report.get("race_id")
        race = report.get("race_session")
        quali = report.get("qualifying_session")
        if not race_id or not race or not quali:
            continue

        raw = race_dir / "raw"
        openf1_race = read_json(raw / f"session_result_session_key-{race['session_key']}.json") if (raw / f"session_result_session_key-{race['session_key']}.json").is_file() else []
        openf1_quali = read_json(raw / f"session_result_session_key-{quali['session_key']}.json") if (raw / f"session_result_session_key-{quali['session_key']}.json").is_file() else []
        openf1_grid = read_json(raw / f"starting_grid_session_key-{quali['session_key']}.json") if (raw / f"starting_grid_session_key-{quali['session_key']}.json").is_file() else []

        jolpica_results = find_jolpica(race_dir, "results")
        jolpica_quali = find_jolpica(race_dir, "qualifying")
        jolpica_race_rows = []
        jolpica_quali_rows = []
        jolpica_race = {}
        if jolpica_results:
            races = jolpica_results["MRData"]["RaceTable"]["Races"]
            if len(races) == 1:
                jolpica_race = races[0]
                jolpica_race_rows = jolpica_race.get("Results", [])
        if jolpica_quali:
            races = jolpica_quali["MRData"]["RaceTable"]["Races"]
            if len(races) == 1:
                jolpica_quali_rows = races[0].get("QualifyingResults", [])

        openf1_top3 = sorted(
            (int(row["position"]), int(row["driver_number"]))
            for row in openf1_race
            if isinstance(row.get("position"), int) and 1 <= row["position"] <= 3
        )
        jolpica_top3 = sorted(
            (int(row["position"]), int(row["number"]))
            for row in jolpica_race_rows
            if str(row.get("position", "")).isdigit() and 1 <= int(row["position"]) <= 3
        )
        if openf1_top3 and jolpica_top3 and openf1_top3 != jolpica_top3:
            mismatches.append({"race_id": race_id, "field": "top3", "openf1": openf1_top3, "jolpica": jolpica_top3, "resolution": "unresolved"})

        openf1_grid_rows = sorted(
            (int(row["position"]), int(row["driver_number"]))
            for row in openf1_grid
            if isinstance(row.get("position"), int)
        )
        jolpica_grid_rows = sorted(
            (int(row["grid"]), int(row["number"]))
            for row in jolpica_race_rows
            if str(row.get("grid", "")).isdigit()
        )
        if openf1_grid_rows and jolpica_grid_rows and openf1_grid_rows != jolpica_grid_rows:
            mismatches.append({"race_id": race_id, "field": "grid", "openf1": openf1_grid_rows, "jolpica": jolpica_grid_rows, "resolution": "unresolved"})

        openf1_drivers = sorted({int(row["driver_number"]) for row in openf1_quali if "driver_number" in row})
        jolpica_drivers = sorted({int(row["number"]) for row in jolpica_quali_rows if str(row.get("number", "")).isdigit()})
        if openf1_drivers and jolpica_drivers and openf1_drivers != jolpica_drivers:
            mismatches.append({"race_id": race_id, "field": "qualifying_driver_set", "openf1": openf1_drivers, "jolpica": jolpica_drivers, "resolution": "unresolved"})

        openf1_date = race.get("date_start", "")[:10]
        jolpica_date = jolpica_race.get("date")
        if openf1_date and jolpica_date and openf1_date != jolpica_date:
            mismatches.append({"race_id": race_id, "field": "race_date", "openf1": openf1_date, "jolpica": jolpica_date, "resolution": "unresolved"})

        summary.append({
            "race_id": race_id,
            "round": ROUND_BY_RACE.get(race_id),
            "openf1_race_rows": len(openf1_race),
            "openf1_grid_rows": len(openf1_grid),
            "openf1_quali_rows": len(openf1_quali),
            "jolpica_race_available": bool(jolpica_race_rows),
            "jolpica_quali_available": bool(jolpica_quali_rows),
            "mismatch_count": sum(row["race_id"] == race_id for row in mismatches),
        })

    output = Path(output) if output is not None else root / "data" / "verification"
    output.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(summary).to_csv(output / "cross_source_summary.csv", index=False)
    pd.DataFrame(mismatches, columns=["race_id", "field", "openf1", "jolpica", "resolution"]).to_csv(output / "cross_source_mismatches.csv", index=False)
    (output / "cross_source_mismatches.json").write_text(json.dumps(mismatches, indent=2), encoding="utf-8")
    return {"races": len(summary), "mismatches": len(mismatches)}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    print(json.dumps(crosscheck(args.root, args.output), indent=2))


if __name__ == "__main__":
    main()
