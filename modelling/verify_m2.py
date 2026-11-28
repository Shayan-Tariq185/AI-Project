"""Read-only structural checks for recovered M2 draft exports."""
import argparse
import hashlib
import json
from pathlib import Path

import pandas as pd

from build_lap_table import FEATURE_COLUMNS

ROOT = Path(__file__).resolve().parent


def verify(root=ROOT):
    data = Path(root) / "data"
    lap = data / "lap"
    failures = []

    def check(condition, message):
        if not condition:
            failures.append(message)

    try:
        podium = pd.read_csv(data / "training_table.csv")
        check(len(podium) == 159 and podium.race_id.nunique() == 8, "expected 159 rows across 8 recovered races")
        check(not podium.duplicated(["race_id", "driver_number"]).any(), "duplicate podium keys")
        check(podium.top3_finish.isin([0, 1]).all(), "invalid podium labels")
        check(podium.groupby("race_id").top3_finish.sum().eq(3).all(), "expected three positives per race")
        check(podium.quali_gap_s.dropna().ge(0).all(), "negative qualifying gap")
        check(len(pd.read_csv(data / "sample_race.csv")) == 20, "invalid Bahrain sample")
        schedule = pd.read_csv(data / "schedule.csv")
        check(len(schedule) == 10 and schedule.status.eq("completed").sum() == 8, "invalid recovered schedule coverage")

        for race, group in podium.groupby("race_id"):
            slug = race.removesuffix("_gp").replace("_", "-")
            result = pd.read_csv(data / "results" / f"{slug}_podium.csv")
            check(sorted(result.position) == [1, 2, 3], f"{race}: invalid podium positions")
            check(set(result.driver_number) == set(group.loc[group.top3_finish.eq(1), "driver_number"]),
                  f"{race}: podium driver mismatch")

        features = pd.read_csv(lap / "lap_features.csv")
        labels = pd.read_csv(lap / "lap_labels.csv")
        check(not features.empty, "lap export is empty")
        check(list(features) == FEATURE_COLUMNS, "lap feature schema mismatch")
        check(list(labels) == ["example_id", "lap_time_actual_seconds"], "lap label schema mismatch")
        check(features.example_id.is_unique and labels.example_id.is_unique
              and set(features.example_id) == set(labels.example_id), "lap key mismatch")
        check(features.notna().all().all(), "missing lap features")
        check(labels.lap_time_actual_seconds.gt(0).all(), "nonpositive or missing lap target")
        check(features.compound.isin(["SOFT", "MEDIUM", "HARD"]).all(), "unsupported lap compound")
        check(features.tyre_age_laps.ge(0).all(), "invalid tyre age")
        age = (pd.to_datetime(features.prediction_time_utc, utc=True, format="mixed")
               - pd.to_datetime(features.weather_observed_at_utc, utc=True, format="mixed")).dt.total_seconds()
        coverage = pd.read_csv(lap / "lap_coverage.csv")
        by_session = features.groupby(["race_id", "session_key"]).size()
        accepted = coverage.set_index(["race_id", "session_key"]).accepted
        check(accepted[accepted.gt(0)].sort_index().equals(by_session.sort_index()), "lap coverage count mismatch")
        handoff = json.loads((lap / "handoff.json").read_text(encoding="utf-8"))
        check(handoff["approved_for_modeling"] is False and handoff["review_status"] == "unresolved",
              "recovered lap handoff must remain draft")
        policy = json.loads((lap / "policy_decisions.json").read_text(encoding="utf-8"))
        check(policy == handoff["assumption_decisions"], "lap policy differs from handoff")
        check(age.between(0, policy["A2"]["max_age_seconds"]).all(), "lap weather outside observed time window")
        for entry in handoff["files"]:
            path = (lap / entry["relative_path"]).resolve()
            if not path.is_relative_to(lap.resolve()):
                failures.append("lap handoff path escapes package")
                continue
            check(hashlib.sha256(path.read_bytes()).hexdigest() == entry["sha256"],
                  f"lap handoff hash mismatch: {path.name}")
            table = pd.read_csv(path) if path.suffix == ".csv" else pd.DataFrame(
                [json.loads(path.read_text(encoding="utf-8"))])
            check(len(table) == entry["row_count"] and list(table) == entry["ordered_columns"],
                  f"lap handoff manifest shape mismatch: {path.name}")
    except (OSError, KeyError, TypeError, ValueError) as error:
        failures.append(str(error))

    return {"passed": not failures, "failures": failures}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=ROOT)
    args = parser.parse_args()
    report = verify(args.root)
    print(json.dumps(report, indent=2))
    return 0 if report["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
