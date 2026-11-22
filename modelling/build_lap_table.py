"""Build a clean historical practice lap table when real stint/cache evidence exists."""
import argparse
import json
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parent
FEATURE_COLUMNS = [
    "example_id", "race_id", "session_key", "driver_number", "driver_name",
    "driver_id", "circuit_id", "lap_number", "prediction_time_utc",
    "compound", "tyre_age_laps", "track_temperature_c",
    "weather_observed_at_utc",
]


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def build_flag_windows(control, session_end=None):
    """Build conservative lap-filter windows from session race-control logs."""
    windows = []
    active_track = None
    active_sector = {}

    for message in control:
        date = message.get("date")
        if not isinstance(date, str):
            continue
        timestamp = pd.Timestamp(date)
        if timestamp.tzinfo is None:
            timestamp = timestamp.tz_localize("UTC")
        else:
            timestamp = timestamp.tz_convert("UTC")

        flag = str(message.get("flag", "") or "").upper()
        text = str(message.get("message", "") or "").upper()
        sector = message.get("sector")

        if flag in ("YELLOW", "DOUBLE YELLOW", "RED") or "SAFETY CAR" in text or "VSC" in text or "SC " in text:
            if sector is not None:
                active_sector[sector] = active_sector.get(sector)
                if active_sector[sector] is None:
                    active_sector[sector] = timestamp
            elif active_track is None:
                active_track = timestamp

        if flag == "CLEAR" or "GREEN FLAG" in text or "GREEN LIGHT" in text:
            if sector is not None:
                start = active_sector.pop(sector, None)
                if start is not None:
                    windows.append({"start": start, "end": timestamp, "sector": sector, "kind": "sector"})
            elif active_track is not None:
                windows.append({"start": active_track, "end": timestamp, "sector": None, "kind": "track"})
                active_track = None

    if active_track is not None:
        windows.append({
            "start": active_track,
            "end": session_end,
            "sector": None,
            "kind": "track_unclosed",
        })
    for sector, start in active_sector.items():
        if start is not None:
            windows.append({
                "start": start,
                "end": session_end,
                "sector": sector,
                "kind": "sector_unclosed",
            })
    return windows


def lap_overlaps_windows(lap_start, lap_duration, windows):
    if not isinstance(lap_duration, (int, float)) or lap_duration <= 0:
        return False
    lap_end = lap_start + pd.Timedelta(seconds=float(lap_duration))
    for window in windows:
        if window["end"] is None:
            return False
        if lap_start < window["end"] and lap_end > window["start"]:
            return True
    return False


def build_lap_table(root=ROOT, max_weather_age_seconds=None):
    root = Path(root)
    feature_rows = []
    label_rows = []
    coverage = []

    for data_dir in sorted((root / "data").glob("2024_*")):
        raw = data_dir / "raw"
        sessions_paths = list(raw.glob("sessions_*.json"))
        if not sessions_paths:
            continue
        sessions = read_json(sessions_paths[0])
        report_paths = [
            data_dir / "quality_report.json",
            data_dir / "offline_quality_report.json",
            data_dir / "report.json",
            data_dir / "offline_report.json",
        ]
        report = next(
            (read_json(path) for path in report_paths if path.is_file()),
            {},
        )
        race = report.get("race_session")
        if not race:
            continue
        race_start = pd.Timestamp(race["date_start"])
        if race_start.tzinfo is None:
            race_start = race_start.tz_localize("UTC")
        else:
            race_start = race_start.tz_convert("UTC")

        practice_sessions = [
            session for session in sessions
            if session.get("meeting_key") == race["meeting_key"]
            and session.get("session_type") == "Practice"
            and str(session.get("session_name", "")).startswith("Practice ")
        ]
        race_id = report.get("race_id", data_dir.name.replace("2024_", "2024_") + "_gp")

        for practice in sorted(practice_sessions, key=lambda item: item["date_start"]):
            session_key = practice["session_key"]
            laps_path = raw / f"laps_session_key-{session_key}.json"
            stints_path = raw / f"stints_session_key-{session_key}.json"
            weather_path = raw / f"weather_session_key-{session_key}.json"
            drivers_path = raw / f"drivers_session_key-{session_key}.json"
            control_path = raw / f"race_control_session_key-{session_key}.json"
            if not laps_path.is_file():
                continue

            laps = read_json(laps_path)
            stints = read_json(stints_path) if stints_path.is_file() else []
            weather = read_json(weather_path) if weather_path.is_file() else []
            drivers = read_json(drivers_path) if drivers_path.is_file() else []
            control = read_json(control_path) if control_path.is_file() else []
            driver_map = {driver["driver_number"]: driver.get("full_name", "") for driver in drivers}

            weather_frame = pd.DataFrame(weather)
            if not weather_frame.empty and "date" in weather_frame and "track_temperature" in weather_frame:
                weather_frame["_date"] = pd.to_datetime(weather_frame["date"], utc=True, errors="coerce")
                weather_frame["_track"] = pd.to_numeric(weather_frame["track_temperature"], errors="coerce")
                if "rainfall" in weather_frame:
                    weather_frame["_rain"] = pd.to_numeric(weather_frame["rainfall"], errors="coerce").fillna(0)
                else:
                    weather_frame["_rain"] = 0.0
                weather_frame = weather_frame.sort_values("_date")

            counts = {
                "race_id": race_id,
                "session_key": session_key,
                "session_name": practice.get("session_name"),
                "raw_laps": len(laps),
                "opening_lap": 0,
                "pit_out": 0,
                "pit_in": 0,
                "flagged": 0,
                "deleted": 0,
                "wet": 0,
                "invalid_target": 0,
                "no_stint_match": 0,
                "missing_weather": 0,
                "accepted": 0,
                "slow_lap_115pct": 0,
                "slow_lap_107pct": 0,
                "unverified_flag_window_laps": 0,
                "flag_windows": 0,
                "unclosed_flag_windows": 0,
                "outlier_policy": "retain_slow_laps; mark for M3 review",
            }

            session_end = pd.Timestamp(practice["date_end"])
            if session_end.tzinfo is None:
                session_end = session_end.tz_localize("UTC")
            else:
                session_end = session_end.tz_convert("UTC")
            flag_windows = build_flag_windows(control, session_end=session_end)
            counts["flag_windows"] = len(flag_windows)
            counts["unclosed_flag_windows"] = sum(
                window["kind"].endswith("unclosed") for window in flag_windows
            )

            laps_sorted = sorted(laps, key=lambda lap: (lap.get("driver_number", 0), lap.get("lap_number", 0)))
            pit_out_numbers = {
                (lap.get("driver_number"), lap.get("lap_number"))
                for lap in laps_sorted if lap.get("is_pit_out_lap") is True
            }

            deleted_laps = set()
            for message in control:
                text = str(message.get("message", "")).upper()
                import re
                car = re.search(r"\bCAR\s+(\d+)\b", text)
                lap_number = re.search(r"\bLAP\s+(\d+)\b", text)
                if "DELETED" in text and car and lap_number:
                    deleted_laps.add((int(car.group(1)), int(lap_number.group(1))))

            practice_fastest = fastest_lap(laps) if 'fastest_lap' in globals() else None
            if practice_fastest is None:
                durations = [
                    lap.get("lap_duration") for lap in laps
                    if isinstance(lap.get("lap_duration"), (int, float))
                    and lap.get("lap_duration") > 0
                ]
                practice_fastest = min(durations) if durations else None

            for lap in laps_sorted:
                lap_number = lap.get("lap_number")
                driver_number = lap.get("driver_number")
                duration = lap.get("lap_duration")

                if lap_number is None or lap_number <= 1:
                    counts["opening_lap"] += 1
                    continue
                if lap.get("is_pit_out_lap") is True:
                    counts["pit_out"] += 1
                    continue
                if (driver_number, lap_number - 1) in pit_out_numbers:
                    counts["pit_in"] += 1
                    continue
                if (driver_number, lap_number) in deleted_laps:
                    counts["deleted"] += 1
                    continue
                if not isinstance(duration, (int, float)) or duration <= 0:
                    counts["invalid_target"] += 1
                    continue
                sectors = [lap.get(f"duration_sector_{index}") for index in (1, 2, 3)]
                if not all(isinstance(value, (int, float)) and value > 0 for value in sectors):
                    counts["invalid_target"] += 1
                    continue

                lap_start = lap.get("date_start")
                if not isinstance(lap_start, str):
                    counts["invalid_target"] += 1
                    continue
                timestamp = pd.Timestamp(lap_start)
                if timestamp.tzinfo is None:
                    timestamp = timestamp.tz_localize("UTC")
                else:
                    timestamp = timestamp.tz_convert("UTC")
                if timestamp >= race_start:
                    counts["invalid_target"] += 1
                    continue

                closed_windows = [window for window in flag_windows if not window["kind"].endswith("unclosed")]
                unclosed_windows = [window for window in flag_windows if window["kind"].endswith("unclosed")]
                if lap_overlaps_windows(timestamp, duration, closed_windows):
                    counts["flagged"] += 1
                    continue
                if lap_overlaps_windows(timestamp, duration, unclosed_windows):
                    counts["unverified_flag_window_laps"] += 1
                    continue

                matching = [
                    stint for stint in stints
                    if stint.get("session_key") == session_key
                    and stint.get("driver_number") == driver_number
                    and isinstance(stint.get("lap_start"), int)
                    and isinstance(stint.get("lap_end"), int)
                    and stint["lap_start"] <= lap_number <= stint["lap_end"]
                ]
                if len(matching) != 1:
                    counts["no_stint_match"] += 1
                    continue

                stint = matching[0]
                compound = stint.get("compound")
                tyre_age_at_start = stint.get("tyre_age_at_start")
                if compound in ("INTERMEDIATE", "WET"):
                    counts["wet"] += 1
                    continue
                if compound not in ("SOFT", "MEDIUM", "HARD"):
                    counts["invalid_target"] += 1
                    continue
                if isinstance(tyre_age_at_start, bool) or not isinstance(tyre_age_at_start, (int, float)):
                    counts["invalid_target"] += 1
                    continue

                eligible = pd.DataFrame()
                if "_date" in weather_frame:
                    eligible = weather_frame[
                        weather_frame["_date"].le(timestamp)
                        & weather_frame["_track"].notna()
                    ]
                if eligible.empty:
                    counts["missing_weather"] += 1
                    continue
                latest = eligible.iloc[-1]
                weather_age = (timestamp - latest["_date"]).total_seconds()
                if max_weather_age_seconds is not None and weather_age > max_weather_age_seconds:
                    counts["missing_weather"] += 1
                    continue
                if latest["_rain"] > 0:
                    counts["wet"] += 1
                    continue

                if practice_fastest and duration / practice_fastest > 1.15:
                    counts["slow_lap_115pct"] += 1
                if practice_fastest and duration / practice_fastest > 1.07:
                    counts["slow_lap_107pct"] += 1

                example_id = f"{race_id}-{session_key}-{driver_number}-{lap_number}"
                feature_rows.append({
                    "example_id": example_id,
                    "race_id": race_id,
                    "session_key": session_key,
                    "driver_number": driver_number,
                    "driver_name": driver_map.get(driver_number, ""),
                    "driver_id": f"openf1_driver_{driver_number}",
                    "circuit_id": f"openf1_circuit_{practice.get('circuit_key', 'unknown')}",
                    "lap_number": lap_number,
                    "prediction_time_utc": timestamp.isoformat(),
                    "compound": compound,
                    "tyre_age_laps": tyre_age_at_start + (lap_number - stint["lap_start"]),
                    "track_temperature_c": float(latest["_track"]),
                    "weather_observed_at_utc": latest["_date"].isoformat(),
                })
                label_rows.append({
                    "example_id": example_id,
                    "lap_time_actual_seconds": float(duration),
                })
                counts["accepted"] += 1
            coverage.append(counts)

    features = pd.DataFrame(feature_rows, columns=FEATURE_COLUMNS)
    labels = pd.DataFrame(label_rows, columns=["example_id", "lap_time_actual_seconds"])
    if features.duplicated("example_id").any():
        raise ValueError("Duplicate lap example IDs")
    if not set(features["example_id"]).issuperset(set(labels["example_id"])) or not set(features["example_id"]).issubset(set(labels["example_id"])):
        raise ValueError("Lap features and labels do not have matching example IDs")
    return features, labels, pd.DataFrame(coverage)


def sha256(path):
    import hashlib
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def write_lap_sidecars(output, features, labels, coverage, root):
    root = Path(root)
    drivers = []
    circuits = []
    lineage = []

    race_dirs = sorted((root / "data").glob("2024_*"))
    for race_dir in race_dirs:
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
        race_session = report.get("race_session")
        practice = report.get("practice_session")
        qualifying = report.get("qualifying_session")
        if not race_id:
            continue

        circuit_id = None
        if race_session:
            circuit_id = f"openf1_circuit_{race_session.get('circuit_key', 'unknown')}"
            circuits.append({
                "race_id": race_id,
                "circuit_id": circuit_id,
                "openf1_circuit_key": race_session.get("circuit_key"),
                "jolpica_circuit_id": None,
                "layout_version": "openf1_unreviewed",
                "review_status": "unresolved",
            })

        if practice:
            drivers_path = race_dir / "raw" / f"drivers_session_key-{practice['session_key']}.json"
        else:
            drivers_path = None
        if drivers_path and drivers_path.is_file():
            for driver in read_json(drivers_path):
                drivers.append({
                    "race_id": race_id,
                    "driver_id": f"openf1_driver_{driver['driver_number']}",
                    "driver_number": driver["driver_number"],
                    "driver_name": driver.get("full_name", ""),
                    "openf1_driver_number": driver["driver_number"],
                    "jolpica_driver_id": None,
                    "review_status": "unresolved",
                })

    pd.DataFrame(drivers, columns=[
        "race_id", "driver_id", "driver_number", "driver_name",
        "openf1_driver_number", "jolpica_driver_id", "review_status",
    ]).to_csv(output / "drivers.csv", index=False)
    pd.DataFrame(circuits, columns=[
        "race_id", "circuit_id", "openf1_circuit_key",
        "jolpica_circuit_id", "layout_version", "review_status",
    ]).to_csv(output / "circuits.csv", index=False)

    if not features.empty:
        records = []
        for row in features.to_dict("records"):
            example_id = row["example_id"]
            cutoff = row["prediction_time_utc"]
            for field in [
                "example_id", "race_id", "session_key", "driver_number", "driver_name",
                "driver_id", "circuit_id", "lap_number", "prediction_time_utc",
                "compound", "tyre_age_laps", "track_temperature_c",
                "weather_observed_at_utc",
            ]:
                records.append({
                    "task": "lap_time",
                    "row_key": json.dumps({"example_id": example_id}),
                    "field_name": field,
                    "selected_source": "openf1",
                    "source_record_refs": json.dumps([{
                        "source": "openf1",
                        "relative_path": f"lap_features.csv",
                        "record_key": example_id,
                        "sha256": sha256(output / "lap_features.csv"),
                    }]),
                    "derived_from": "[]",
                    "observed_at_utc": cutoff if field in ("lap_number", "prediction_time_utc") else None,
                    "available_at_utc": cutoff,
                    "retrieved_at_utc": None,
                    "review_status": "unresolved",
                    "reviewer": "",
                    "reviewed_at_utc": None,
                    "resolution_notes": "Requires M2 stint, weather, clean-lap and crosswalk review",
                })
    else:
        records = []
    pd.DataFrame(records, columns=[
        "task", "row_key", "field_name", "selected_source", "source_record_refs",
        "derived_from", "observed_at_utc", "available_at_utc", "retrieved_at_utc",
        "review_status", "reviewer", "reviewed_at_utc", "resolution_notes",
    ]).to_csv(output / "lineage.csv", index=False)

    examples = []
    for row in features.to_dict("records"):
        examples.append({
            "example_id": row["example_id"],
            "session_name": "Practice",
            "clean_flying_lap_verified": False,
            "stint_lap_start": None,
            "stint_lap_end": None,
            "tyre_age_at_start": None,
            "lap_start_utc": row["prediction_time_utc"],
            "lap_end_utc": None,
            "target_available_at_utc": None,
            "stint_available_at_utc": None,
            "compound": row["compound"],
        })
    pd.DataFrame(examples, columns=[
        "example_id", "session_name", "clean_flying_lap_verified",
        "stint_lap_start", "stint_lap_end", "tyre_age_at_start",
        "lap_start_utc", "lap_end_utc", "target_available_at_utc",
        "stint_available_at_utc", "compound",
    ]).to_csv(output / "examples.csv", index=False)

    pd.DataFrame([{
        "unresolved_issues": [
            "Lap dataset has no M2-approved clean practice laps",
            "Stint and tire-age evidence requires collection/review",
            "Weather availability and freshness require review",
        ],
    }]).to_csv(output / "quality.csv", index=False)
    (output / "quality.json").write_text(json.dumps({
        "unresolved_issues": [
            "Lap dataset has no M2-approved clean practice laps",
            "Stint and tire-age evidence requires collection/review",
            "Weather availability and freshness require review",
        ],
    }, indent=2), encoding="utf-8")

    unresolved_path = Path(__file__).parent / "m2_lap_handoff" / "unresolved_records.template.csv"
    if unresolved_path.is_file():
        (output / "unresolved_records.csv").write_text(
            unresolved_path.read_text(encoding="utf-8-sig"),
            encoding="utf-8",
        )
    unresolved_rows = []
    for row in coverage.to_dict("records"):
        for field in (
            "no_stint_match",
            "missing_weather",
            "invalid_target",
            "deleted",
            "wet",
            "unverified_flag_window_laps",
        ):
            count = int(row.get(field, 0) or 0)
            if count:
                unresolved_rows.append({
                    "candidate_id": f"{row['race_id']}-{row['session_key']}-{field}",
                    "race_id": row["race_id"],
                    "session_key": row["session_key"],
                    "driver_number": "",
                    "lap_number": "",
                    "field_name": field,
                    "original_values": str(count),
                    "source_record_refs": "[]",
                    "reason": f"{count} laps quarantined or excluded by {field}",
                    "status": "unresolved",
                    "disposition": "quarantine",
                    "owner": "M2",
                    "proposed_action": "Human review against cached evidence",
                    "resolution": "",
                    "evidence_path": f"data/lap/lap_coverage.csv",
                    "reviewer": "",
                    "reviewed_at_utc": "",
                })
    unresolved_template = pd.read_csv(unresolved_path) if unresolved_path.is_file() else pd.DataFrame()
    unresolved_columns = list(unresolved_template.columns) if not unresolved_template.empty else [
        "candidate_id", "race_id", "session_key", "driver_number", "lap_number",
        "field_name", "original_values", "source_record_refs", "reason", "status",
        "disposition", "owner", "proposed_action", "resolution", "evidence_path",
        "reviewer", "reviewed_at_utc",
    ]
    pd.DataFrame(unresolved_rows, columns=unresolved_columns).to_csv(
        output / "unresolved_records.csv",
        index=False,
    )

    weather_records = []
    for race_dir in race_dirs:
        raw = race_dir / "raw"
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
        practice = report.get("practice_session")
        if not practice:
            continue
        weather_path = raw / f"weather_session_key-{practice['session_key']}.json"
        if weather_path.is_file():
            for row in read_json(weather_path):
                weather_records.append({
                    "session_key": practice["session_key"],
                    "date": row.get("date"),
                    "available_at_utc": None,
                    "track_temperature": row.get("track_temperature"),
                })
    pd.DataFrame(weather_records, columns=[
        "session_key", "date", "available_at_utc", "track_temperature",
    ]).to_csv(output / "weather.csv", index=False)

    category = {
        "approved_for_modeling": False,
        "lap_rows": len(features),
        "compound_counts": features["compound"].value_counts().to_dict() if not features.empty else {},
        "circuits": features["circuit_id"].value_counts().to_dict() if not features.empty else {},
        "tyre_age_min": int(features["tyre_age_laps"].min()) if not features.empty else None,
        "tyre_age_max": int(features["tyre_age_laps"].max()) if not features.empty else None,
        "track_temperature_min_c": float(features["track_temperature_c"].min()) if not features.empty else None,
        "track_temperature_max_c": float(features["track_temperature_c"].max()) if not features.empty else None,
    }
    (output / "category_coverage.json").write_text(json.dumps(category, indent=2), encoding="utf-8")

    policy_decisions = {
        "A1": {
            "status": "proposed",
            "convention": "completed_laps_before_target",
            "stint_lap_start_is_inclusive": True,
            "formula": "tyre_age_at_start + (lap_number - stint_lap_start)",
            "evidence": "OpenF1 stint lap_start/lap_end and tyre_age_at_start caches",
            "review_required": True,
        },
        "A2": {
            "status": "proposed",
            "matching": "latest_available_at_or_before_cutoff",
            "max_age_seconds": 300,
            "evidence": "5-minute cutoff; weather observations are roughly 1-minute cadence",
            "review_required": True,
        },
        "A3": {
            "status": "proposed",
            "scope": "clean_normal_practice_flying_laps",
            "supported_compounds": ["SOFT", "MEDIUM", "HARD"],
            "excluded_compounds": ["INTERMEDIATE", "WET"],
            "review_required": True,
        },
    }
    (output / "policy_decisions.json").write_text(json.dumps(policy_decisions, indent=2), encoding="utf-8")

    evidence_files = [
        ("features", "lap_features.csv"),
        ("labels", "lap_labels.csv"),
        ("metadata", "lap_coverage.csv"),
        ("metadata", "quality.json"),
        ("crosswalk", "drivers.csv"),
        ("crosswalk", "circuits.csv"),
        ("lineage", "lineage.csv"),
        ("metadata", "weather.csv"),
        ("metadata", "policy_decisions.json"),
    ]
    records = []
    for role, name in evidence_files:
        path = output / name
        table = pd.read_csv(path) if path.suffix == ".csv" else pd.DataFrame([json.loads(path.read_text())])
        records.append({
            "role": role,
            "relative_path": name,
            "sha256": sha256(path),
            "row_count": len(table),
            "ordered_columns": list(table.columns),
        })
    handoff_races = []
    for race_dir in race_dirs:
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
        race = report.get("race_session")
        race_id = report.get("race_id")
        if not race or race_id is None:
            continue
        race_id = report["race_id"]
        race_features = features[features["race_id"] == race_id] if not features.empty else features
        eligible = sorted({f"openf1_driver_{number}" for number in race_features["driver_number"].dropna().unique()}) if not race_features.empty else []
        practice = report.get("practice_session") or {}
        qualifying = report.get("qualifying_session") or {}
        handoff_races.append({
            "race_id": race_id,
            "race_start_utc": race["date_start"],
            "source_session_keys": {
                "practice": [practice["session_key"]] if practice else [],
                "qualifying": qualifying.get("session_key"),
                "race": race["session_key"],
            },
            "eligible_driver_ids": eligible,
            "prediction_cutoffs_utc": {},
        })

    policy_decisions = {
        "A1": {
            "status": "proposed",
            "convention": "completed_laps_before_target",
            "stint_lap_start_is_inclusive": True,
            "formula": "tyre_age_at_start + (lap_number - stint_lap_start)",
            "evidence": "OpenF1 stint lap_start/lap_end and tyre_age_at_start caches",
            "review_required": True,
        },
        "A2": {
            "status": "proposed",
            "matching": "latest_available_at_or_before_cutoff",
            "max_age_seconds": 300,
            "evidence": "5-minute cutoff because practice weather observations are roughly 1-minute cadence",
            "review_required": True,
        },
        "A3": {
            "status": "proposed",
            "scope": "clean_normal_practice_flying_laps",
            "supported_compounds": ["SOFT", "MEDIUM", "HARD"],
            "excluded_compounds": ["INTERMEDIATE", "WET"],
            "filter_order": [
                "opening lap",
                "pit-out lap",
                "lap before a pit-out lap",
                "deleted lap",
                "overlap with verified race-control flag window",
                "missing weather",
                "rainfall",
                "invalid duration/sector",
                "unclosed flag window quarantined",
            ],
            "slow_lap_policy": "retain; mark 107% and 115% of practice fastest lap in coverage",
            "review_required": True,
        },
    }
    (output / "policy_decisions.json").write_text(
        json.dumps(policy_decisions, indent=2),
        encoding="utf-8",
    )

    handoff = {
        "handoff_id": "M2-LAP-DRAFT-2024-300S-NOT-APPROVED",
        "contract_version": "2.0",
        "task": "lap_time",
        "stage_or_mode": "historical",
        "files": records,
        "races": handoff_races,
        "lineage_path": "lineage.csv",
        "crosswalk_paths": ["drivers.csv", "circuits.csv"],
        "quality_report_path": "quality.json",
        "assumption_decisions": {
            "A1": policy_decisions["A1"],
            "A2": policy_decisions["A2"],
            "A3": policy_decisions["A3"],
        },
        "review_status": "unresolved",
        "reviewer": "",
        "reviewed_at_utc": None,
        "approved_for_modeling": False,
    }
    (output / "handoff.json").write_text(json.dumps(handoff, indent=2), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--max-weather-age-seconds", type=float)
    args = parser.parse_args()

    features, labels, coverage = build_lap_table(
        args.root,
        max_weather_age_seconds=args.max_weather_age_seconds,
    )
    output = args.output or args.root / "data" / "lap"
    output.mkdir(parents=True, exist_ok=True)
    features.to_csv(output / "lap_table.csv", index=False)
    features.to_csv(output / "lap_features.csv", index=False)
    labels.to_csv(output / "lap_labels.csv", index=False)
    coverage.to_csv(output / "lap_coverage.csv", index=False)
    write_lap_sidecars(output, features, labels, coverage, args.root)
    coverage_summary = {
        "lap_rows": len(features),
        "race_sessions": int(coverage["race_id"].nunique()) if not coverage.empty else 0,
        "approved_for_modeling": False,
        "max_weather_age_seconds": args.max_weather_age_seconds,
    }
    (output / "lap_coverage.json").write_text(json.dumps(coverage_summary, indent=2), encoding="utf-8")
    print(json.dumps(coverage_summary, indent=2))


if __name__ == "__main__":
    main()
