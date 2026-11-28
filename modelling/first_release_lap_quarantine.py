"""Generate per-example release quarantine reasons after replaying draft lap evidence."""
import argparse
import json
from pathlib import Path

import pandas as pd

from build_2024_handoffs import csv_file
from lap_admission_audit import audit


def quarantine(package, source, output):
    counts = audit(package, source)
    if counts["approvals"]:
        raise ValueError("Expected the unapproved lap draft")
    reviews = pd.read_csv(package / "lap_candidate_audit.csv")
    examples = pd.read_csv(package / "examples.csv")
    weather = pd.read_csv(package / "weather.csv")
    features = pd.read_csv(package / "lap_features.csv")
    rows = reviews.merge(examples, on="example_id", validate="one_to_one")
    rows = rows.merge(features[["example_id", "weather_observed_at_utc"]], on="example_id", validate="one_to_one")
    known_weather = set(zip(
        weather.loc[weather.available_at_utc.notna(), "session_key"],
        pd.to_datetime(weather.loc[weather.available_at_utc.notna(), "date"], utc=True, format="mixed"), strict=True))
    reasons = []
    for r in rows.itertuples(index=False):
        if r.candidate_disposition != "hold_for_review":
            continue
        missing = []
        if pd.isna(r.stint_available_at_utc):
            missing.append("stint_state_availability_missing")
        if (r.session_key, pd.Timestamp(r.weather_observed_at_utc)) not in known_weather:
            missing.append("weather_publication_missing")
        if pd.isna(r.target_available_at_utc):
            missing.append("target_publication_missing")
        if not r.clean_flying_lap_verified:
            missing.append("clean_lap_attestation_missing")
        if not missing:
            raise ValueError(f"Unexpected fully evidenced draft row: {r.example_id}")
        reasons.append(dict(example_id=r.example_id, race_id=r.race_id,
                            disposition="quarantine", blockers=json.dumps(missing)))
    if len(reasons) != counts["retained"]:
        raise ValueError("Quarantine count differs from audited retained count")
    csv_file(output, pd.DataFrame(reasons))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for field in ("package", "source", "output"):
        parser.add_argument(f"--{field}", type=Path, required=True)
    args = parser.parse_args()
    if args.output.resolve().is_relative_to(args.source.resolve()) or args.output.resolve().is_relative_to(args.package.resolve()):
        parser.error("Keep the quarantine output outside the input directories")
    quarantine(args.package, args.source, args.output)
