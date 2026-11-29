"""Validate complete event packets and run the saved academic RFs."""
from copy import deepcopy
from datetime import date, datetime, timezone
from urllib.parse import urlparse
from uuid import uuid4

import pandas as pd

from f1_dashboard.academic_inputs import podium_inputs
from f1_dashboard.contracts import matched_picks, utc
from modelling.historical_data import RF_FEATURES
from modelling.historical_experiments import OUTPUT, load_artifact

PACKET_SCHEMA = "apex-event-v1"
MODES = {"post_qualifying": "academic-post-qualifying", "post_grid": "academic-post-grid"}
RACE_FIELDS = {"race_id", "name", "circuit", "local_date", "start_utc"}
PRACTICE_WEATHER = {"practice_air_temp_c", "practice_track_temp_c", "practice_rainfall"}
QUALIFYING_WEATHER = {"qualifying_air_temp_c", "qualifying_track_temp_c", "qualifying_rainfall"}
DRIVER_FIELDS = {"driver_number", "driver_name", "qualifying_position", "qualifying_gap_seconds",
                 "practice_gap_seconds"}
OFFICIAL_DOMAINS = ("fia.com", "formula1.com")


def _fields(record, required, label):
    if not isinstance(record, dict) or record.keys() != required:
        raise ValueError(f"{label} requires exactly these fields: {', '.join(sorted(required))}.")


def _timestamp(value):
    if not isinstance(value, str) or "T" not in value:
        raise ValueError("Supply timestamps in UTC ISO 8601 format.")
    return utc(value)


def source_url(value, *, official=False):
    if not isinstance(value, str):
        raise ValueError("Supply an HTTPS source URL.")
    parsed = urlparse(value)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password:
        raise ValueError("Supply an HTTPS source URL.")
    if official and not any(parsed.hostname == domain or parsed.hostname.endswith(f".{domain}")
                            for domain in OFFICIAL_DOMAINS):
        raise ValueError("Use an FIA or Formula 1 source URL.")
    return value


def _evidence(sources, required, cutoff):
    _fields(sources, required, "Source evidence")
    observed = {}
    for section, record in sources.items():
        basic = {"url", "observed_through_utc", "published_utc"}
        captured = isinstance(record, dict) and "capture" in record
        _fields(record, basic | ({"capture", "companions"} if captured else set()), section)
        source_url(record["url"], official=section in {"schedule", "grid"})
        observation = record["observed_through_utc"]
        observed[section] = _timestamp(observation) if observation is not None or not captured else None
        publication = record["published_utc"]
        if not captured:
            if not observed[section] <= _timestamp(publication) <= cutoff:
                raise ValueError(f"{section} evidence must be observed and published by the cutoff.")
            continue
        capture = record["capture"]
        if record["url"] != capture["url"] or not isinstance(record["companions"], list):
            raise ValueError(f"{section} capture identity or companion references are invalid.")
        for reference in [capture, *record["companions"]]:
            _fields(reference, {"url", "fetched_utc", "sha256", "content_type"}, "Capture reference")
            source_url(reference["url"])
            sha = reference["sha256"]
            if (not isinstance(sha, str) or len(sha) != 64 or
                    any(c not in "0123456789abcdef" for c in sha) or _timestamp(reference["fetched_utc"]) > cutoff):
                raise ValueError(f"{section} capture was unavailable by cutoff or has invalid integrity.")
        fetched = _timestamp(capture["fetched_utc"])
        published = _timestamp(publication) if publication is not None else None
        if ((observed[section] is not None and observed[section] > (published or fetched))
                or (published is not None and published > fetched)):
            raise ValueError(f"{section} observation, publication and capture times conflict.")
        if section == "qualifying_weather" and observed[section] is None:
            raise ValueError("Qualifying weather requires documented observation times.")
        if section in {"qualifying", "grid"} and publication is None:
            raise ValueError(f"{section} requires an explicit official publication timestamp.")
    if observed["qualifying"] is not None and observed["qualifying_weather"] > observed["qualifying"]:
        raise ValueError("Qualifying weather must fall within the completed qualifying evidence.")
    if observed.get("practice") is not None and observed["qualifying"] is not None and observed["practice"] >= observed["qualifying"]:
        raise ValueError("Practice evidence must precede qualifying.")
    if observed.get("grid") is not None and observed["qualifying"] is not None and observed["grid"] < observed["qualifying"]:
        raise ValueError("Final grid evidence must follow qualifying.")


def validate_packet(packet, stage, *, prospective, now):
    _fields(packet, {"schema", "stage", "race", "cutoff_utc", "entrant_numbers",
                     "weather", "drivers", "sources"}, "Event packet")
    if packet["schema"] != PACKET_SCHEMA or stage not in MODES or packet["stage"] != stage:
        raise ValueError("Packet schema or selected stage does not match.")
    race = packet["race"]
    _fields(race, RACE_FIELDS, "Race")
    if any(not isinstance(v, str) or not v.strip() for v in race.values()):
        raise ValueError("Supply a complete race identity.")
    date.fromisoformat(race["local_date"])
    cutoff = _timestamp(packet["cutoff_utc"])
    start = _timestamp(race["start_utc"])
    if cutoff >= start or (prospective and not cutoff <= now < start):
        raise ValueError("The cutoff must precede race start, and prospective inference must run between cutoff and start.")

    weather = packet["weather"]
    _fields(weather, QUALIFYING_WEATHER | PRACTICE_WEATHER, "Session weather")
    if any(weather[key] is None for key in QUALIFYING_WEATHER):
        raise ValueError("Qualifying air temperature, track temperature and rainfall are required.")
    drivers = packet["drivers"]
    if not isinstance(drivers, list) or not 18 <= len(drivers) <= 22:
        raise ValueError("Supply the complete 18–22 entrant field.")
    grid = stage == "post_grid"
    driver_fields = DRIVER_FIELDS | ({"grid_position", "pit_lane"} if grid else set())
    for driver in drivers:
        _fields(driver, driver_fields, "Entrant")
        if (type(driver["driver_number"]) is not int or not isinstance(driver["driver_name"], str)
                or not driver["driver_name"].strip()):
            raise ValueError("Driver numbers must be integers and names must be present.")
        if (driver["qualifying_position"] is None) != (driver["qualifying_gap_seconds"] is None):
            raise ValueError("A classified entrant requires both qualifying rank and gap.")
    numbers = packet["entrant_numbers"]
    if (not isinstance(numbers, list) or any(type(n) is not int for n in numbers)
            or sorted(numbers) != sorted(d["driver_number"] for d in drivers)):
        raise ValueError("Entrant rows must match the declared complete stage roster.")

    numeric_values = [*weather.values(), *(driver[field] for driver in drivers
                      for field in driver_fields - {"driver_number", "driver_name"})]
    if any(v is not None and (type(v) not in (int, float) or not -120 <= v <= 120) for v in numeric_values):
        raise ValueError("Model inputs must be finite JSON numbers between -120 and 120 or null.")
    required = {"schedule", "roster", "qualifying", "qualifying_weather"}
    if grid:
        required.add("grid")
    if any(weather[key] is not None for key in PRACTICE_WEATHER) or any(
            driver["practice_gap_seconds"] is not None for driver in drivers):
        required.add("practice")
    if prospective:
        _evidence(packet["sources"], required, cutoff)
    return podium_inputs(pd.DataFrame(drivers).assign(**weather), stage)


def predict_event(packet, stage, *, prospective, now=None, directory=None):
    validation_time = now or datetime.now(timezone.utc)
    packet = deepcopy(packet)
    frame = validate_packet(packet, stage, prospective=prospective, now=validation_time)
    model, metadata = load_artifact(directory or OUTPUT, stage)
    if list(frame.columns) != metadata["features"] or metadata["features"] != RF_FEATURES[stage]:
        raise ValueError("Input features differ from the saved RF schema.")
    scores = model.predict_proba(frame)[:, list(model.classes_).index(1)]
    created_at = now or datetime.now(timezone.utc)
    if prospective and created_at >= _timestamp(packet["race"]["start_utc"]):
        raise ValueError("Race start passed before inference completed.")
    ranked = sorted(zip(packet["drivers"], scores, strict=True),
                    key=lambda pair: (-pair[1], pair[0]["driver_number"]))
    return {
        "schema_version": 2, "forecast_id": str(uuid4()), "demo": False,
        "input_kind": "source_packet" if prospective else "scenario",
        "race": packet["race"], "created_at_utc": created_at.isoformat(), "cutoff_utc": packet["cutoff_utc"],
        "model_version": f'{metadata["schema"]}:{stage}:{metadata["hashes"]["model.joblib"]}',
        "source_manifest_sha256": metadata["source_manifest_sha256"],
        "mode": MODES[stage], "picks": [str(d["driver_number"]) for d, _ in ranked[:3]],
        "driver_names": {str(d["driver_number"]): d["driver_name"] for d, _ in ranked},
        "scores": {str(d["driver_number"]): float(score) for d, score in ranked},
        "input_snapshot": packet,
    }


def compare_official_result(snapshot, result, *, now=None):
    now = now or datetime.now(timezone.utc)
    _fields(result, {"race_id", "start_utc", "published_utc", "source_url", "podium"}, "Result")
    start = _timestamp(snapshot["race"]["start_utc"])
    if (snapshot.get("input_kind") != "source_packet" or result["race_id"] != snapshot["race"]["race_id"]
            or _timestamp(result["start_utc"]) != start):
        raise ValueError("Result event identity must match the saved prospective forecast.")
    if not start < _timestamp(result["published_utc"]) <= now:
        raise ValueError("Result publication must be after race start and available now.")
    source_url(result["source_url"], official=True)
    if result["source_url"] in {record["url"] for record in snapshot["input_snapshot"]["sources"].values()}:
        raise ValueError("Supply an independent race classification source.")
    podium = result["podium"]
    if not isinstance(podium, list) or any(type(n) is not int or not 1 <= n <= 999 for n in podium):
        raise ValueError("Supply three official driver numbers in finishing order.")
    return matched_picks(snapshot["picks"], list(map(str, podium)))
