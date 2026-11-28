"""Retrospective feature builders for the academic experiments."""
from bisect import bisect_right
from collections import Counter
import gzip
from hashlib import sha256
import html
import json
from pathlib import Path
import re

import pandas as pd


DATA = Path(__file__).resolve().parent / "data" / "academic_history"
NS = 1_000_000_000
KEYS = ["race_id", "driver_number"]
Q_FEATURES = [
    "qualifying_position", "qualifying_gap_seconds", "practice_gap_seconds",
    "qualifying_air_temp_c", "qualifying_track_temp_c", "qualifying_rainfall",
    "practice_air_temp_c", "practice_track_temp_c", "practice_rainfall",
]
RF_FEATURES = {
    "post_qualifying": Q_FEATURES,
    "post_grid": [*Q_FEATURES, "grid_position", "pit_lane"],
}
LAP_FEATURES = ["circuit", "compound", "tyre_age_laps", "track_temperature_c"]
COMPOUNDS = {"SOFT", "MEDIUM", "HARD"}


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def read_cache(path):
    return json.loads(gzip.decompress(path.read_bytes()))


def read_record(record):
    body = record["body"]
    if sha256(body.encode("utf-8")).hexdigest() != record["source"]["sha256"]:
        raise ValueError(f"Raw response mismatch for {record['source']['url']}")
    return json.loads(body)


def session_window(session, control, next_start, practice=False):
    """Use the stream time axis and a conservative scheduled practice cap."""
    if not session.get("stream_start_utc") or not session.get("end_utc"):
        raise ValueError("Missing session timing")
    origin = pd.Timestamp(session["stream_start_utc"])
    scheduled_start = (pd.Timestamp(session["start_utc"]) - origin).value
    scheduled_end = (pd.Timestamp(session["end_utc"]) - origin).value
    limit = (pd.Timestamp(next_start) - origin).value
    starts = [r["ts_ns"] for r in control if r["flag"] == "GREEN"
              and "PIT EXIT OPEN" in r["message"]]
    ends = [r["ts_ns"] for r in control if r["flag"] == "CHEQUERED"
            and r["scope"] == "Track" and scheduled_start < r["ts_ns"] < limit]
    start = max(scheduled_start, min(starts, default=scheduled_start))
    end = min(scheduled_end, min(ends, default=scheduled_end)) if practice else max(ends, default=scheduled_end)
    if not 0 <= start < end < limit:
        raise ValueError("Invalid pre-race session window")
    return start, end


def weather_features(rows, window, prefix):
    start, end = window
    matched = [r for r in rows if start <= r["ts_ns"] <= end]
    result = {}
    for name in ("air_temp_c", "track_temp_c", "rainfall"):
        values = [r[name] for r in matched if r.get(name) is not None]
        result[f"{prefix}_{name}"] = (int(any(values)) if name == "rainfall"
                                      else float(pd.Series(values).median())) if values else None
    return result


def timed_lap(lap, window):
    start, end = window
    return (lap["lap"] > 1 and lap["is_accurate"] is True and lap["deleted"] is False
            and lap["pit_in_ns"] is None and lap["pit_out_ns"] is None
            and lap["track_status"] == "1"
            and all((lap[field] or 0) > 0 for field in ("lap_time_ns", "s1_ns", "s2_ns", "s3_ns"))
            and lap["start_ns"] is not None and lap["end_ns"] is not None
            and start <= lap["start_ns"] < lap["end_ns"] <= end)


def practice_rows(data, race_id, race_start, circuit, next_start):
    practice = data["practice"]
    window = session_window(practice, data["practice_control"], next_start, practice=True)
    laps = data["practice_laps"]
    deleted = {(str(r["driver_number"]), r["lap"]) for r in data["practice_control"]
               if r.get("driver_number") and r.get("lap") and "DELETED" in r["message"].upper()}
    unique = Counter((lap["driver"], lap["lap"]) for lap in laps)
    eligible = [lap for lap in laps if unique[lap["driver"], lap["lap"]] == 1
                and (lap["driver"], lap["lap"]) not in deleted and timed_lap(lap, window)]
    best = {}
    for lap in eligible:
        driver = int(lap["driver"])
        best[driver] = min(best.get(driver, float("inf")), lap["lap_time_ns"])
    fastest = min(best.values(), default=0)
    gaps = {driver: (duration - fastest) / NS for driver, duration in best.items()}
    weather = sorted(data["practice_weather"], key=lambda r: r["ts_ns"])
    times = [sample["ts_ns"] for sample in weather]
    weather_counts = Counter(times)
    by_key = {(lap["driver"], lap["lap"]): lap for lap in laps
              if unique[lap["driver"], lap["lap"]] == 1}
    origin = pd.Timestamp(practice["stream_start_utc"])
    rows = []
    for lap in eligible:
        previous = by_key.get((lap["driver"], lap["lap"] - 1))
        age = lap["tyre_age"]
        # A consecutive observation on the same set supports age at the start.
        if (lap["compound"] not in COMPOUNDS or not isinstance(age, int) or age < 1
                or previous is None or previous["pit_in_ns"] is not None
                or previous["compound"] != lap["compound"] or previous["tyre_age"] != age - 1):
            continue
        index = bisect_right(times, lap["start_ns"]) - 1
        if index < 0:
            continue
        sample = weather[index]
        freshness = (lap["start_ns"] - sample["ts_ns"]) / NS
        if (weather_counts[sample["ts_ns"]] != 1 or freshness > 300
                or sample["rainfall"] is not False or sample["track_temp_c"] is None):
            continue
        rows.append(dict(race_id=race_id, race_start_utc=race_start, circuit=circuit,
                         session=practice["key"], driver_number=int(lap["driver"]), lap=lap["lap"],
                         lap_start_utc=(origin + pd.Timedelta(lap["start_ns"], unit="ns")).isoformat(),
                         weather_utc=(origin + pd.Timedelta(sample["ts_ns"], unit="ns")).isoformat(),
                         weather_age_s=freshness, compound=lap["compound"], tyre_age_laps=age,
                         track_temperature_c=sample["track_temp_c"], duration_s=lap["lap_time_ns"] / NS))
    # Eligibility defines the retrospective pace cohort only. This threshold is
    # never a model input or a held-out circuit baseline.
    best_dry = min((row["duration_s"] for row in rows), default=0)
    for row in rows:
        row["slow_for_review"] = row["duration_s"] > 1.07 * best_dry
    return rows, gaps, weather_features(weather, window, "practice")


def parse_grid(record, overrides, qualifying_numbers):
    markup = record["table"]
    headings = [html.unescape(re.sub("<[^>]+>", "", cell)).strip()
                for cell in re.findall(r"<th\b[^>]*>(.*?)</th>", markup, flags=re.S)]
    if headings[:2] != ["Pos.", "No."]:
        raise ValueError("Unexpected official grid table schema")
    slots = {}
    for row in re.findall(r"<tr\b[^>]*>(.*?)</tr>", markup, flags=re.S):
        cells = [re.sub("<[^>]+>", "", cell).strip()
                 for cell in re.findall(r"<td\b[^>]*>(.*?)</td>", row, flags=re.S)]
        if not cells:
            continue
        position, number = cells[:2]
        if not number.isdecimal() or int(number) in slots:
            raise ValueError("Invalid official grid driver number")
        if position.isdecimal():
            slots[int(number)] = (int(position), 0)
    for number in overrides.get("pit_lane", []):
        slots[number] = (None, 1)
    for number in overrides.get("withdrawn", []):
        slots.pop(number, None)
    numeric = [slot for slot, pit in slots.values() if not pit]
    if len(numeric) != len(set(numeric)) or len(slots) < 18 or not set(slots) <= qualifying_numbers:
        raise ValueError("Incomplete or conflicting official grid")
    if qualifying_numbers - slots.keys() - set(overrides.get("withdrawn", [])):
        raise ValueError("Qualifiers missing from the official grid without disposition")
    if any(re.search(r"pit[ -]lane", note, re.I) for note in record["notes"]) and not overrides.get("pit_lane"):
        raise ValueError("Pit-lane note requires explicit reconciliation")
    return slots


def podium_rows(data, race_id, race_start, practice_gaps, practice_weather, disqualified):
    qualifying = data["qualifying"]
    records = data["qualifying_results"]
    numbers = [int(r["driver_number"]) for r in records]
    if len(set(numbers)) != len(records) or len(records) < 18:
        raise ValueError("Duplicate or incomplete qualifying roster")
    podium = {int(r["driver_number"]) for r in data["race_results"] if r["position"] in (1, 2, 3)}
    if len(podium) != 3 or not podium <= set(numbers):
        raise ValueError("Podium labels disagree with qualifying roster")
    times = {}
    for record in records:
        valid = [record[key] for key in ("q1_ns", "q2_ns", "q3_ns") if record.get(key)]
        if valid and int(record["driver_number"]) not in disqualified:
            times[int(record["driver_number"])] = min(valid)
    fastest = min(times.values(), default=0)
    window = session_window(qualifying, data["qualifying_control"], race_start)
    weather = weather_features(data["qualifying_weather"], window, "qualifying")
    return [dict(race_id=race_id, race_start_utc=race_start, driver_number=number,
                 driver_name=r["full_name"], qualifying_position=r["position"] if number in times else None,
                 qualifying_gap_seconds=(times[number] - fastest) / NS if number in times else None,
                 practice_gap_seconds=practice_gaps.get(number), podium=int(number in podium),
                 **weather, **practice_weather)
            for number, r in zip(numbers, records, strict=True)]


def build_tables():
    manifest = json.loads((DATA / "manifest.json").read_text(encoding="utf-8"))
    for name, expected in manifest.items():
        if digest(DATA / name) != expected:
            raise ValueError(f"Snapshot SHA-256 mismatch for {name}")
    decisions = json.loads((DATA / "grid_decisions.json").read_text(encoding="utf-8"))
    qualifying_rows, grid_rows, laps, exclusions = [], [], [], []
    for name in sorted(manifest):
        if name.startswith("catalogue-") or not name.endswith(".json.gz"):
            continue
        cache = read_cache(DATA / name)
        race_id = cache["event"]["key"]
        race_start = cache["race_start_utc"]
        data = {key: read_record(record) for key, record in cache.items()
                if isinstance(record, dict) and "body" in record}
        practice_weather = dict.fromkeys([field for field in Q_FEATURES if field.startswith("practice_")
                                          and field != "practice_gap_seconds"])
        gaps = {}
        next_start = next(s["start_utc"] for s in cache["event"]["sessions"] if s["slug"] == "qualifying")
        try:
            rows, gaps, practice_weather = practice_rows(data, race_id, race_start,
                                                         cache["event"]["circuit"], next_start)
            laps.extend(rows)
        except (KeyError, ValueError) as error:
            exclusions.append([race_id, "practice", str(error)])
        try:
            rows = podium_rows(data, race_id, race_start, gaps, practice_weather,
                               decisions.get(race_id, {}).get("qualifying_disqualified", []))
            qualifying_rows.extend(rows)
        except (KeyError, ValueError) as error:
            exclusions.append([race_id, "post_qualifying", str(error)])
            continue
        try:
            slots = parse_grid(cache["grid"], decisions.get(race_id, {}), {r["driver_number"] for r in rows})
            matched = [dict(r, grid_position=slots[r["driver_number"]][0], pit_lane=slots[r["driver_number"]][1])
                       for r in rows if r["driver_number"] in slots]
            if sum(row["podium"] for row in matched) != 3:
                raise ValueError("Grid roster does not cover all podium labels")
            grid_rows.extend(matched)
        except (KeyError, ValueError) as error:
            exclusions.append([race_id, "post_grid", str(error)])
    return {"post_qualifying": pd.DataFrame(qualifying_rows),
            "post_grid": pd.DataFrame(grid_rows), "lap": pd.DataFrame(laps)}, exclusions
