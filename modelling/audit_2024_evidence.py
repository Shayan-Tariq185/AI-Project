"""Investigate recovered M2 review records and practice examples without approving them."""
import argparse
from collections import Counter
from pathlib import Path
import re

import pandas as pd

from build_2024_handoffs import EVENTS, FIA, csv_file, json_file, read, report
from build_lap_table import build_flag_windows, lap_overlaps_windows
import lap_model
from podium_handoff import sha256

ROOT = Path(__file__).resolve().parent


FIA_FINDINGS = {
    ("2024_australia_gp", "ENTRANTS"): (
        "FIA Car 23 notice records the withdrawal of car 2 (Sargeant) and Albon's chassis change.",
        "2024%20Australian%20Grand%20Prix%20-%20Information%20-%20Car%2023.pdf"),
    ("2024_saudi_arabia_gp", "QUALIFYING"): (
        "FIA final classification lists Zhou as not classified and Oliver Bearman in P11.",
        "2024%20Saudi%20Arabian%20Grand%20Prix%20-%20Final%20Qualifying%20Classification.pdf"),
    ("2024_monaco_gp", "QUALIFYING"): (
        "FIA decisions 37 and 38 disqualify cars 20 and 27 from qualifying. Both gaps and positions are null.",
        "2024%20Monaco%20Grand%20Prix%20-%20Infringement%20-%20Car%2020%20-%20Technical%20non-compliance.pdf"),
}

FIA_DOCUMENTS = "https://www.fia.com/sites/default/files/decision-document/"


def get_raw(directory, kind, key):
    return read(directory / "raw" / f"{kind}_session_key-{key}.json")


def investigate(source, output):
    issues = pd.read_csv(ROOT / "verification/issues_expanded.csv", keep_default_na=False)
    events = pd.read_csv(ROOT / "verification/qualifying_lap_events_expanded.csv", keep_default_na=False)
    facts, event_findings = {}, []
    for rid in sorted(issues.race_id.unique()):
        name = rid[5:-3]
        directory = source / "data" / f"2024_{name}"
        info = report(directory)
        qk, pk, rk = (info[f"{k}_session"]["session_key"] for k in ("qualifying", "practice", "race"))
        q_rows = get_raw(directory, "session_result", qk)
        labels = get_raw(directory, "session_result", rk)
        q_laps = get_raw(directory, "laps", qk)
        p_laps = get_raw(directory, "laps", pk)
        control = get_raw(directory, "race_control", qk)
        weather = get_raw(directory, "weather", qk)
        drivers = {r["driver_number"] for r in get_raw(directory, "drivers", qk)}
        grid = {r["driver_number"]: r["position"] for r in get_raw(directory, "starting_grid", qk)}
        jr, = (directory / "raw/jolpica").glob("*_results.json.json")
        jq, = (directory / "raw/jolpica").glob("*_qualifying.json.json")
        jolpica_race, = read(jr)["MRData"]["RaceTable"]["Races"]
        jolpica_qual, = read(jq)["MRData"]["RaceTable"]["Races"]
        j_grid = {int(r["number"]): int(r["grid"]) for r in jolpica_race["Results"]}
        j_positions = {int(r["number"]): int(r["position"]) for r in jolpica_qual["QualifyingResults"]}
        q_diff = [(r["driver_number"], r["position"], j_positions.get(r["driver_number"]))
                  for r in q_rows if r["position"] != j_positions.get(r["driver_number"])]
        open_top = sorted((r["position"], r["driver_number"]) for r in labels
                          if r["position"] is not None and r["position"] <= 3)
        jol_top = sorted((int(r["position"]), int(r["number"])) for r in jolpica_race["Results"]
                         if int(r["position"]) <= 3)
        q_start, q_end = (pd.Timestamp(info["qualifying_session"][f"date_{x}"]) for x in ("start", "end"))
        weather_times = [pd.Timestamp(x["date"]) for x in weather]
        stage = pd.read_csv(directory / "post_qualifying_entrants.csv")
        for event in events.loc[events.race_id.eq(rid)].to_dict("records"):
            exact = [i for i, row in enumerate(control, 1)
                     if row["message"] == event["message"] and pd.Timestamp(row["date"]) == pd.Timestamp(event["message_utc"])]
            n, lap = event["driver_number"], event["lap_number"]
            candidates = [row for row in q_laps if str(row["driver_number"]) == str(n)
                          and str(row["lap_number"]) == str(lap)] if n and lap else []
            event_findings.append({**event, "raw_message_rows": ";".join(map(str, exact)),
                                   "matched_lap_rows": len(candidates),
                                   "matched_lap_duration_s": candidates[0]["lap_duration"] if len(candidates) == 1 else None,
                                   "cache_sha256": sha256(directory / f"raw/race_control_session_key-{qk}.json"),
                                   "investigation": "Message/UTC matched" if exact else "Message/UTC anchor unresolved",
                                   "remaining": "Confirm final FIA decision and effect on valid best lap"})
        fia = FIA + EVENTS[name] + "%20Grand%20Prix"
        facts[rid] = ({
            "ENTRANTS": f"Qualifying roster {len(drivers)}. Drivers exclusive to either roster/grid: {sorted(drivers ^ grid.keys())}. "
                        f"Roster/final result symmetric difference: {sorted(drivers ^ j_grid.keys())}. Stage withdrawal timing pending.",
            "QUALIFYING": f"OpenF1/Jolpica classification differences (car, OpenF1, Jolpica): {q_diff}. "
                          f"Draft nulls: {stage.isna().sum().loc[lambda values: values.gt(0)].to_dict()}.",
            "LAP-VALIDITY": f"{len(q_laps)} lap rows. {sum('DELETED' in x['message'] or 'REINSTATED' in x['message'] for x in control)} "
                            "race-control deletion/reinstatement messages. See event audit.",
            "PRACTICE": f"{info['practice_session']['session_name']} ({pk}) has {len(p_laps)} cached laps. "
                        "Final clean-lap selection and availability pending.",
            "WEATHER": f"{len(weather_times)} samples, {sum(not q_start <= t <= q_end for t in weather_times)} outside "
                       "scheduled qualifying window. Publication cutoff pending.",
            "GRID": f"Grid disagreements (car, OpenF1, Jolpica): "
                    f"{[(n, grid.get(n), j_grid.get(n)) for n in sorted(grid.keys() | j_grid.keys()) if grid.get(n) != j_grid.get(n)]}. "
                    "FIA final revision, penalties and pit lane require independent review.",
            "CUTOFF-Q": f"Scheduled normal qualifying end {q_end.isoformat()}. Actual input publication/cutoff pending.",
            "CUTOFF-G": f"Race scheduled start {info['race_session']['date_start']}. Final-grid publication/cutoff pending.",
            "LABELS": f"Cached top three (position, car): OpenF1 {open_top}, Jolpica {jol_top}. "
                      "Official final classification/penalties remain review items.",
        }, fia)
    issues["investigation"] = [facts[rid][0].get(category, "See event audit for cached message and lap anchors.")
                               for rid, category in zip(issues.race_id, issues.category, strict=True)]
    issues["fia_document_index"] = [facts[rid][1] for rid in issues.race_id]
    officials = [FIA_FINDINGS.get((r.race_id, r.category)) for r in issues.itertuples(index=False)]
    issues["official_finding"] = [item[0] if item else "" for item in officials]
    issues["official_document"] = [FIA_DOCUMENTS + item[1] if item else "" for item in officials]
    csv_file(output / "issue_investigation.csv", issues)
    csv_file(output / "qualifying_event_investigation.csv", pd.DataFrame(event_findings))


def control_records(control, message):
    return [(i, pd.Timestamp(row["date"])) for i, row in enumerate(control, 1)
            if row["message"].strip().upper() == message]


def audit_laps(source, output):
    f = pd.read_csv(output / "lap_features.csv")
    y = pd.read_csv(output / "lap_labels.csv")
    f.attrs["mode"] = "historical"
    lap_model.validate(f)
    lap_model.validate_labels(y, f.example_id)
    rows, sessions = [], []
    for (rid, session_key), group in f.groupby(["race_id", "session_key"]):
        directory = source / "data" / rid.removesuffix("_gp")
        names = ("laps", "stints", "weather", "race_control", "drivers")
        raw = {name: get_raw(directory, name, session_key) for name in names}
        info = report(directory)
        practice = info["practice_session"]
        end = pd.Timestamp(practice["date_end"])
        start = pd.Timestamp(practice["date_start"])
        control = raw["race_control"]
        finishes = control_records(control, "SESSION FINISHED")
        chequered = control_records(control, "CHEQUERED FLAG")
        if len(finishes) == len(chequered) == 1:
            boundary = min(finishes[0][1], chequered[0][1])
        else:
            boundary = None
        flags = build_flag_windows(control, session_end=end)
        deleted = set()
        for message in sorted(control, key=lambda row: pd.Timestamp(row["date"])):
            text = message["message"].upper()
            match = re.search(r"\bCAR (\d+)\b.*?\bLAP (\d+)\b", text)
            if not match:
                continue
            key = tuple(map(int, match.groups()))
            if "REINSTATED" in text:
                deleted.discard(key)
            elif "DELETED" in text:
                deleted.add(key)
        candidates = {}
        for index, row in enumerate(raw["laps"], 1):
            candidates.setdefault((row["driver_number"], row["lap_number"]), []).append((index, row))
        weather = sorted((pd.Timestamp(r["date"]), i, r) for i, r in enumerate(raw["weather"], 1)
                         if r.get("track_temperature") is not None)
        fastest = min(r["lap_duration"] for r in raw["laps"] if isinstance(r.get("lap_duration"), (int, float))
                      and r["lap_duration"] > 0)
        identities = {d["driver_number"]: d["full_name"] for d in raw["drivers"]}
        labels = y.set_index("example_id").lap_time_actual_seconds
        digests = {name: sha256(directory / f"raw/{name}_session_key-{session_key}.json") for name in names}
        sessions.append(dict(race_id=rid, session_key=int(session_key), sha256=digests,
                             finished_control_row=finishes[0][0] if len(finishes) == 1 else None,
                             chequered_control_row=chequered[0][0] if len(chequered) == 1 else None,
                             conservative_session_boundary_utc=boundary.isoformat() if boundary else None))
        for r in group.itertuples(index=False):
            n, number = r.driver_number, r.lap_number
            cached_laps = candidates.get((n, number), [])
            lap_idx, original = cached_laps[0] if cached_laps else (None, {})
            timestamp = pd.Timestamp(r.prediction_time_utc)
            target = labels[r.example_id]
            stints = [(i, s) for i, s in enumerate(raw["stints"], 1)
                      if s["session_key"] == session_key and s["driver_number"] == n
                      and s["lap_start"] <= number <= s["lap_end"]]
            stint_index, stint = stints[0] if len(stints) == 1 else (None, {})
            earlier = [(t, i, w) for t, i, w in weather if t <= timestamp]
            observed, weather_index, w = earlier[-1] if earlier else (None, None, {})
            age = (timestamp - observed).total_seconds() if observed is not None else None
            problems = []
            if len(cached_laps) != 1 or original["lap_duration"] != target or pd.Timestamp(original["date_start"]) != timestamp:
                problems.append("lap key/target/source mismatch")
            if not stint or r.compound != stint["compound"] or r.tyre_age_laps != stint["tyre_age_at_start"] + number - stint["lap_start"]:
                problems.append("A1 stint derivation mismatch")
            if age is None or age > 300 or observed != pd.Timestamp(r.weather_observed_at_utc) or w["track_temperature"] != r.track_temperature_c or w.get("rainfall") != 0:
                problems.append("A2 weather replay mismatch")
            if not start <= timestamp <= end or timestamp >= pd.Timestamp(info["race_session"]["date_start"]):
                problems.append("lap outside scheduled practice time")
            if r.driver_name != identities.get(n) or r.circuit_id != f"openf1_circuit_{practice['circuit_key']}":
                problems.append("identity/circuit mismatch")
            if (number <= 1 or original.get("is_pit_out_lap") is not False
                    or any(x["is_pit_out_lap"] for _, x in candidates.get((n, number+1), []))
                    or any((original.get(f"duration_sector_{i}") or 0) <= 0 for i in (1,2,3))
                    or lap_overlaps_windows(timestamp, target, flags)):
                problems.append("A3 candidate filter discrepancy")
            # A lap can finish after the signal. Only a start at/after it is excluded here.
            after_signal = boundary is not None and timestamp >= boundary
            outcome = ("exclude_from_candidate_cohort" if after_signal or (n, number) in deleted
                       else "hold_for_review")
            rows.append(dict(example_id=r.example_id, race_id=rid, session_key=session_key,
                             lap_row=lap_idx, stint_row=stint_index, weather_row=weather_index,
                             lap_start_utc=timestamp.isoformat(), scheduled_practice_end_utc=end.isoformat(),
                             race_control_end_utc=boundary.isoformat() if boundary else None,
                             at_or_after_end_signal=after_signal,
                             deletion_record_matched=(n, number) in deleted,
                             computed_lap_end_utc=(timestamp + pd.to_timedelta(target, unit="s")).isoformat(),
                             candidate_disposition=outcome,
                             observed_weather_age_s=age,
                             above_107pct=target / fastest > 1.07, above_115pct=target / fastest > 1.15,
                             structural_exceptions="; ".join(problems),
                             disposition="quarantine",
                             remaining="Publication/target availability and A1/A2/A3 review are pending"))
    audit = pd.DataFrame(rows)
    csv_file(output / "lap_candidate_audit.csv", audit)
    json_file(output / "lap_candidate_audit.json", dict(
        examples=len(audit), quarantined=len(audit), structural_exceptions=dict(Counter(
            p for p in audit.structural_exceptions if p)), above_107pct=int(audit.above_107pct.sum()),
        above_115pct=int(audit.above_115pct.sum()), approved_examples=0,
        at_or_after_end_signal=int(audit.at_or_after_end_signal.sum()),
        deletion_record_matched=int(audit.deletion_record_matched.sum()),
        excluded_from_candidate_cohort=int(audit.candidate_disposition.eq("exclude_from_candidate_cohort").sum()),
        sessions=sessions))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--lap-package", type=Path, required=True)
    args = parser.parse_args()
    if any(path.resolve().is_relative_to(args.source.resolve()) for path in (args.output, args.lap_package)):
        parser.error("Output must be separate from the extracted source")
    args.output.mkdir(parents=True, exist_ok=True)
    investigate(args.source, args.output)
    handoff_path = args.lap_package / "handoff.json"
    handoff = read(handoff_path)
    if handoff.get("approved_for_modeling") is not False or handoff.get("review_status") != "unresolved":
        parser.error("Lap audit only updates an unresolved draft manifest")
    audit_laps(args.source, args.lap_package)
    audit_names = ("lap_candidate_audit.csv", "lap_candidate_audit.json")
    handoff["files"] = [entry for entry in handoff["files"] if entry["relative_path"] not in audit_names]
    for name in audit_names:
        path = args.lap_package / name
        table = pd.read_csv(path) if path.suffix == ".csv" else pd.DataFrame([read(path)])
        handoff["files"].append(dict(role="metadata", relative_path=name, sha256=sha256(path),
                                     row_count=len(table), ordered_columns=list(table)))
    json_file(handoff_path, handoff)
