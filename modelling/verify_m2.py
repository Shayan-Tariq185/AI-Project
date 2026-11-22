"""Automatic M2 export assertions; this script does not grant M2 approval."""
import argparse
import json
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parent


def verify(root=ROOT):
    root = Path(root)
    failures = []

    training_path = root / "data" / "training_table.csv"
    if not training_path.is_file():
        failures.append("missing training_table.csv")
    else:
        training = pd.read_csv(training_path)
        if training.duplicated(["race_id", "driver_number"]).any():
            failures.append("duplicate race/driver training keys")
        if training["quali_gap_s"].dropna().lt(0).any():
            failures.append("negative qualifying gap")
        podium_totals = training.groupby("race_id")["top3_finish"].sum()
        if not podium_totals.eq(3).all():
            failures.append("race without exactly three podium labels")

    sample_path = root / "data" / "sample_race.csv"
    if not sample_path.is_file():
        failures.append("missing sample_race.csv")
    else:
        sample = pd.read_csv(sample_path)
        if len(sample) != 20:
            failures.append("sample_race.csv must contain 20 drivers")

    schedule_path = root / "data" / "schedule.csv"
    if not schedule_path.is_file():
        failures.append("missing schedule.csv")

    lap_features = root / "data" / "lap" / "lap_features.csv"
    lap_labels = root / "data" / "lap" / "lap_labels.csv"
    if lap_features.is_file() and lap_labels.is_file():
        features = pd.read_csv(lap_features)
        labels = pd.read_csv(lap_labels)
        if set(features["example_id"]) != set(labels["example_id"]):
            failures.append("lap feature/label key mismatch")
        required = [
            "example_id", "race_id", "session_key", "driver_number", "driver_name",
            "driver_id", "circuit_id", "lap_number", "prediction_time_utc",
            "compound", "tyre_age_laps", "track_temperature_c",
            "weather_observed_at_utc",
        ]
        if list(features.columns) != required:
            failures.append("lap feature schema mismatch")

    podium_files = list((root / "data" / "results").glob("*_podium.csv"))
    if len(podium_files) != 8:
        failures.append("expected exactly eight official-podium CSV files")

    training = pd.read_csv(training_path) if training_path.is_file() else pd.DataFrame()
    if len(training) != 159 or training["race_id"].nunique() != 8:
        failures.append("training table must contain 159 rows across 8 collected races")
    elif not training.groupby("race_id")["top3_finish"].sum().eq(3).all():
        failures.append("training table has a race without exactly three podium labels")

    schedule_path = root / "data" / "schedule.csv"
    if schedule_path.is_file():
        schedule = pd.read_csv(schedule_path)
        if len(schedule) != 10:
            failures.append("schedule must contain 8 completed races and 2 2026 upcoming races")

    return {
        "approved": not failures,
        "failures": failures,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=ROOT)
    args = parser.parse_args()
    report = verify(args.root)
    print(json.dumps(report, indent=2))
    return 0 if report["approved"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
