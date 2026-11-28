"""Admission and coverage audit for the real lap draft. No fit is performed."""
import argparse
from bisect import bisect_right
from collections import Counter
import json
from pathlib import Path

import pandas as pd

from audit_2024_evidence import get_raw
from build_2024_handoffs import report
from lap_model import chronological_split, INPUT_COLUMNS, validate, validate_labels
from podium_handoff import sha256


def audit(package, source):
    handoff = json.loads((package / "handoff.json").read_bytes())
    for record in handoff["files"]:
        if sha256(package / record["relative_path"]) != record["sha256"]:
            raise ValueError(f"Draft evidence changed: {record['relative_path']}")
    features = pd.read_csv(package / "lap_features.csv")
    features.attrs["mode"] = "historical"
    features = validate(features)
    labels = validate_labels(pd.read_csv(package / "lap_labels.csv"), features.example_id)
    if list(features) != INPUT_COLUMNS:
        raise ValueError("Unexpected feature schema")
    examples = pd.read_csv(package / "examples.csv").set_index("example_id", verify_integrity=True)
    audit_rows = pd.read_csv(package / "lap_candidate_audit.csv").set_index("example_id", verify_integrity=True)
    targets = labels.set_index("example_id").lap_time_actual_seconds
    if any(set(x.index) != set(features.example_id) for x in (examples, audit_rows, targets)):
        raise ValueError("Draft audit and feature keys differ")
    retained = features[features.example_id.isin(audit_rows.index[
        audit_rows.candidate_disposition.eq("hold_for_review")])]
    if retained.duplicated(["race_id", "session_key", "driver_number", "lap_number"]).any():
        raise ValueError("Duplicate lap identity")
    review = json.loads((package / "lap_candidate_audit.json").read_bytes())
    summaries, sample, reuse = {}, {}, {}
    counts = Counter()
    for record in review["sessions"]:
        rid, key = record["race_id"], record["session_key"]
        directory = source / "data" / rid.removesuffix("_gp")
        raw = {}
        for kind, digest in record["sha256"].items():
            path = directory / "raw" / f"{kind}_session_key-{key}.json"
            if sha256(path) != digest:
                raise ValueError(f"Source hash changed: {path}")
            raw[kind] = get_raw(directory, kind, key)
        rows = retained[(retained.race_id == rid) & (retained.session_key == key)]
        practice = report(directory)["practice_session"]
        if practice["session_key"] != key or not rows.circuit_id.eq(f"openf1_circuit_{practice['circuit_key']}").all():
            raise ValueError(f"Practice session or circuit mismatch: {rid}")
        weather = sorted((pd.Timestamp(w["date"]), ix, w) for ix, w in enumerate(raw["weather"], 1)
                         if w.get("track_temperature") is not None)
        times = [t for t, _, _ in weather]
        roster = {d["driver_number"]: d["full_name"] for d in raw["drivers"]}
        summaries[rid] = {"rows": len(rows), "drivers": int(rows.driver_id.nunique()),
                          "circuit": rows.circuit_id.unique().item()}
        for r in rows.itertuples(index=False):
            a = audit_rows.loc[r.example_id]
            lap = raw["laps"][int(a.lap_row) - 1]
            stints = [(i, s) for i, s in enumerate(raw["stints"], 1)
                      if s["driver_number"] == int(r.driver_number) and s["session_key"] == key
                      and s["lap_start"] <= r.lap_number <= s["lap_end"]]
            i = bisect_right(times, r.prediction_time_utc) - 1
            if i < 0:
                raise ValueError(f"No backward weather observation for {r.example_id}")
            observed, weather_index, w = weather[i]
            if observed != r.weather_observed_at_utc or w["track_temperature"] != r.track_temperature_c or w["rainfall"] != 0:
                raise ValueError(f"Weather replay mismatch for {r.example_id}")
            tied = weather[bisect_right(times, observed - pd.Timedelta(nanoseconds=1)):i+1]
            counts["conflicting_latest_weather_ties"] += len({(x["track_temperature"], x["rainfall"]) for _, _, x in tied}) > 1
            if len(stints) != 1 or int(a.stint_row) != stints[0][0]:
                raise ValueError(f"Stint replay mismatch for {r.example_id}")
            stint = stints[0][1]
            if (r.compound != stint["compound"]
                    or r.tyre_age_laps != stint["tyre_age_at_start"] + r.lap_number - stint["lap_start"]
                    or weather_index != int(a.weather_row)
                    or lap["driver_number"] != int(r.driver_number)
                    or lap["lap_number"] != r.lap_number
                    or pd.Timestamp(lap["date_start"]) != r.prediction_time_utc
                    or lap["lap_duration"] != targets[r.example_id]
                    or roster[int(r.driver_number)] != r.driver_name):
                raise ValueError(f"Raw replay mismatch for {r.example_id}")
            counts["replayed"] += 1
            age = (r.prediction_time_utc - observed).total_seconds()
            if abs(age - float(a.observed_weather_age_s)) > 1e-6:
                raise ValueError(f"Weather age disagrees with audit for {r.example_id}")
            for maximum in (30, 60, 120, 300):
                counts[f"weather_observation_older_than_{maximum}s"] += age > maximum
            initial_age = stint["tyre_age_at_start"]
            counts["nonzero_starting_tyre_age"] += initial_age > 0
            if not reuse and initial_age > 0:
                reuse = dict(example_id=r.example_id, lap=int(r.lap_number),
                             stint_source_row=int(a.stint_row), stint_start_lap=stint["lap_start"],
                             stint_initial_age=initial_age, tyre_age_laps=int(r.tyre_age_laps),
                             compound=r.compound)
            if not sample and r.example_id == "2024_australia_gp-9483-1-3":
                sample = {"example_id": r.example_id, "session_key": key, "lap": int(r.lap_number),
                          "stint_source_row": int(a.stint_row), "stint_start_lap": stint["lap_start"],
                          "stint_end_lap": stint["lap_end"], "stint_initial_age": stint["tyre_age_at_start"],
                          "compound": r.compound, "tyre_age_laps": int(r.tyre_age_laps),
                          "weather_source_row": weather_index, "weather_age_seconds": float(a.observed_weather_age_s),
                          "track_temperature_c": r.track_temperature_c,
                          "lap_start_utc": r.prediction_time_utc.isoformat(),
                          "weather_observed_utc": observed.isoformat()}
    if counts["replayed"] != len(retained):
        raise ValueError("Raw replay missed retained rows")
    races = {r["race_id"]: r for r in handoff["races"]}
    split = chronological_split(retained, races)
    coverage = {}
    for part, ids in split.items():
        frame = retained[retained.race_id.isin(ids)]
        histories = split["train"] + (split["validation"] if part == "test" else [])
        known = retained[retained.race_id.isin(histories)]
        coverage[part] = {"races": ids, "rows": len(frame), "drivers": int(frame.driver_id.nunique()),
                          "unseen_circuit_rows": int((~frame.circuit_id.isin(known.circuit_id)).sum()),
                          "unseen_driver_rows": int((~frame.driver_id.isin(known.driver_id)).sum()),
                          "unseen_compound_rows": int((~frame.compound.isin(known.compound)).sum())}
    subset_examples = examples.loc[retained.example_id]
    weather_sidecar = pd.read_csv(package / "weather.csv")
    lineage = pd.read_csv(package / "lineage.csv")
    return dict(status="DRAFT AUDIT ONLY - NO LR FIT", total_pairs=len(features), retained=len(retained),
                approvals=handoff["approved_for_modeling"], per_race=summaries, coverage=coverage,
                replay=dict(counts), compounds=retained.compound.value_counts().to_dict(),
                distinct_drivers=int(retained.driver_id.nunique()),
                missing_stint_availability=int(subset_examples.stint_available_at_utc.isna().sum()),
                missing_target_availability=int(subset_examples.target_available_at_utc.isna().sum()),
                clean_lap_attestations=int(subset_examples.clean_flying_lap_verified.eq(True).sum()),
                weather_rows_missing_availability=int(weather_sidecar.available_at_utc.isna().sum()),
                weather_sidecar_rows=len(weather_sidecar),
                lineage_rows_missing_availability=int(lineage.available_at_utc.isna().sum()),
                lineage_rows=len(lineage), example=sample, reused_tyre_example=reuse)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--package", required=True, type=Path)
    parser.add_argument("--source", required=True, type=Path)
    args = parser.parse_args()
    print(json.dumps(audit(args.package, args.source), indent=2, allow_nan=False))
