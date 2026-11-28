"""One immutable JSON file per snapshot; independent of Streamlit state."""
import json
from hashlib import sha256
import os
from tempfile import NamedTemporaryFile
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path
from uuid import UUID, uuid4
from .contracts import RaceInputs, matched_picks, utc, validate_inputs
from .predictions import PODIUM_MODEL_VERSION

DEFAULT_ARCHIVE = Path(__file__).resolve().parents[1] / "data" / "saved_forecasts"


def make_snapshot(inputs: RaceInputs, picks: list[str], include_grid: bool,
                  now: datetime | None = None) -> dict:
    validate_inputs(inputs, include_grid)
    matched_picks(picks, picks)
    drivers = {driver.driver_id: driver.name for driver in inputs.drivers}
    if not set(picks) <= drivers.keys():
        raise ValueError("Picks must belong to the input driver field.")
    now = now or datetime.now(timezone.utc)
    if not utc(inputs.cutoff_utc) <= now < utc(inputs.race.start_utc):
        raise ValueError("Snapshots must be created after their cutoff and before race start.")
    return {"schema_version": 1, "forecast_id": str(uuid4()), "demo": True,
            "race": asdict(inputs.race), "created_at_utc": now.isoformat(),
            "cutoff_utc": inputs.cutoff_utc, "model_version": PODIUM_MODEL_VERSION,
            "mode": "grid-updated" if include_grid else "qualifying", "picks": list(picks),
            "driver_names": drivers, "input_snapshot": asdict(inputs)}


def packet_digest(packet):
    return sha256(json.dumps(packet, sort_keys=True, allow_nan=False).encode("utf-8")).hexdigest()


def _validate_academic_record(record):
    from f1_dashboard.academic_forecast import MODES, validate_packet

    packet = record["input_snapshot"]
    if record["demo"] is not False or record["input_kind"] != "source_packet":
        raise ValueError("Only prospective academic forecasts can be archived.")
    if packet["race"] != record["race"] or packet["cutoff_utc"] != record["cutoff_utc"]:
        raise ValueError("Snapshot identity does not match the event packet.")
    stage = packet["stage"]
    if record["mode"] != MODES.get(stage):
        raise ValueError("Snapshot stage does not match the event packet.")
    validate_packet(packet, stage, prospective=True, now=utc(record["created_at_utc"]))
    if record["driver_names"] != {str(d["driver_number"]): d["driver_name"] for d in packet["drivers"]}:
        raise ValueError("Snapshot names do not match the event packet.")
    scores = record["scores"]
    if scores.keys() != record["driver_names"].keys() or any(
            type(score) not in (int, float) or not 0 <= score <= 1
            for score in scores.values()):
        raise ValueError("Invalid snapshot scores.")
    if record["picks"] != sorted(scores, key=lambda n: (-scores[n], int(n)))[:3]:
        raise ValueError("Snapshot picks disagree with the recorded scores.")
    version = record["model_version"].split(":")
    digests = (version[-1], record["source_manifest_sha256"])
    if (version[:2] != ["academic-history-v1", stage] or len(version) != 3 or any(
            len(value) != 64 or any(ch not in "0123456789abcdef" for ch in value) for value in digests)):
        raise ValueError("Invalid academic artifact identity.")
    if str(UUID(record["forecast_id"])) != record["forecast_id"]:
        raise ValueError("Invalid snapshot ID.")


def save_snapshot(snapshot: dict, directory: Path = DEFAULT_ARCHIVE) -> Path:
    academic = snapshot["schema_version"] == 2
    if academic:
        _validate_academic_record(snapshot)
        if datetime.now(timezone.utc) >= utc(snapshot["race"]["start_utc"]):
            raise ValueError("The pre-race save window is closed.")
    content = json.dumps(snapshot, indent=2, allow_nan=False)
    directory.mkdir(parents=True, exist_ok=True)
    identifier = snapshot["forecast_id"] if academic else uuid4()
    path = directory / f"{identifier}.json"
    if not academic:
        with path.open("x", encoding="utf-8") as file:
            file.write(content)
        return path
    # Publish a complete file without ever replacing an existing snapshot.
    with NamedTemporaryFile(dir=directory, suffix=".tmp", delete=False) as file:
        temporary = Path(file.name)
    try:
        temporary.write_text(content, encoding="utf-8")
        try:
            os.link(temporary, path)
        except FileExistsError:
            if path.read_text(encoding="utf-8") != content:
                raise
    finally:
        temporary.unlink()
    return path


def load_snapshots(directory: Path = DEFAULT_ARCHIVE) -> tuple[list[dict], list[str]]:
    records, errors = [], []
    for path in sorted(directory.glob("*.json")):
        try:
            record = json.loads(path.read_text(encoding="utf-8"))
            if record["schema_version"] == 2:
                _validate_academic_record(record)
            elif record["schema_version"] != 1 or record["demo"] is not True:
                raise ValueError("Unsupported prototype archive schema.")
            if not isinstance(record["race"]["name"], str) or not record["race"]["race_id"]:
                raise ValueError("Invalid race identity.")
            if not utc(record["cutoff_utc"]) <= utc(record["created_at_utc"]) < utc(record["race"]["start_utc"]):
                raise ValueError("Invalid pre-race timestamps.")
            matched_picks(record["picks"], record["picks"])
            for code in record["picks"]:
                if not isinstance(record["driver_names"][code], str):
                    raise ValueError("Invalid driver name.")
            if (record["schema_version"] == 1 and record["mode"] not in ("qualifying", "grid-updated")
                    or not record["model_version"]):
                raise ValueError("Invalid forecast metadata.")
            records.append(record)
        except (OSError, ValueError, KeyError, TypeError, AttributeError, ImportError) as error:
            errors.append(f"Skipped {path.name}: {error}")
    return records, errors
