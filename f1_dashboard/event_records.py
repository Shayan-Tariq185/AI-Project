"""Hash-linked experimental forecasts and append-only official classifications."""
from datetime import datetime, timezone
from pathlib import Path
import json
import re

from f1_dashboard.academic_forecast import predict_event, validate_packet
from f1_dashboard.archive import _validate_academic_record
from f1_dashboard.contracts import matched_picks, utc
from f1_dashboard.event_ingestion import classified_table, crosscheck_rank
from f1_dashboard.event_sources import canonical, digest, publish


def now_utc():
    return datetime.now(timezone.utc)


def _load_sealed(path):
    loaded = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(loaded, dict) or loaded.keys() != {"record", "sha256"}:
        raise ValueError("Evidence envelope schema is invalid.")
    if digest(canonical(loaded["record"])) != loaded["sha256"]:
        raise ValueError("Evidence record hash mismatch.")
    return loaded


def _save_sealed(path, record, *, before=None):
    envelope = {"record": record, "sha256": digest(canonical(record))}
    return publish(path, canonical(envelope) + b"\n", before=before), envelope


def verify_captures(packet, providers):
    if any("capture" not in s for s in packet["sources"].values()):
        raise ValueError("Prospective evidence storage requires captured provider bytes.")
    for section in packet["sources"].values():
        for ref in [section["capture"], *section["companions"]]:
            providers.read_reference(ref)


def save_prospective(weekend, stage, *, model_dir=None):
    if weekend.providers.offline:
        raise ValueError("Offline sources cannot save a prospective forecast.")
    packet = weekend.packet(stage)
    return seal_prospective(packet, weekend.providers, model_dir=model_dir)


def seal_prospective(packet, providers, *, model_dir=None):
    if providers.offline:
        raise ValueError("Offline sources cannot save a prospective forecast.")
    stage = packet["stage"]
    validate_packet(packet, stage, prospective=True, now=now_utc())
    verify_captures(packet, providers)
    packet_sha = digest(canonical(packet))
    path = providers.root / "forecasts" / (packet_sha + ".json")
    if path.exists():
        return path, read_forecast(path, providers)
    snapshot = predict_event(packet, stage, prospective=True, directory=model_dir)
    saved = now_utc()
    if not utc(snapshot["created_at_utc"]) <= saved < utc(packet["race"]["start_utc"]):
        raise ValueError("The pre-race save window has closed.")
    record = {"schema": "apex-prospective-evidence-v1", "scope": "experimental-historical-model",
              "packet_sha256": packet_sha, "saved_utc": saved.isoformat(), "forecast": snapshot}
    return _save_sealed(path, record, before=utc(packet["race"]["start_utc"]))


def read_forecast(path, providers):
    envelope = _load_sealed(path)
    record = envelope["record"]
    if record["schema"] != "apex-prospective-evidence-v1" or record["scope"] != "experimental-historical-model":
        raise ValueError("Unexpected prospective evidence scope.")
    model = record["forecast"]
    _validate_academic_record(model)
    packet = model["input_snapshot"]
    if digest(canonical(packet)) != record["packet_sha256"] or path.stem != record["packet_sha256"]:
        raise ValueError("Prospective packet hash mismatch.")
    if not utc(model["created_at_utc"]) <= utc(record["saved_utc"]) < utc(model["race"]["start_utc"]):
        raise ValueError("Prospective save is outside the pre-race window.")
    verify_captures(packet, providers)
    return envelope


def classification(table, fia_text):
    confirmed = crosscheck_rank(table, fia_text)
    result = []
    for number, row in table.items():
        position = confirmed[number][0] if number in confirmed else None
        value = row["Time / Retired"].strip().upper()
        marker = row["Pos."].strip().upper()
        if marker in {"DSQ", "DQ", "EX"} or value in {"DSQ", "DQ", "DISQUALIFIED"}:
            status = "DSQ"
        elif marker == "DNS" or value in {"DNS", "DID NOT START"}:
            status = "DNS"
        elif value in {"DNF", "RET", "RETIRED"}:
            status = "DNF"
        elif position is not None:
            status = "CLASSIFIED"
        elif marker == "NC":
            status = "NC"
        else:
            raise ValueError(f"Unknown official classification status for car {number}.")
        if position is not None and status in {"DSQ", "DNS"}:
            raise ValueError("Official rank conflicts with DNS or DSQ status.")
        result.append({"driver_number": number, "position": position, "status": status})
    if {r["position"] for r in result if r["position"] in (1, 2, 3)
            and r["status"] == "CLASSIFIED"} != {1, 2, 3}:
        raise ValueError("Official classification lacks a validated podium.")
    return sorted(result, key=lambda row: row["driver_number"])


def reconcile(weekend):
    providers = weekend.providers
    if providers.offline:
        raise ValueError("Official reconciliation requires refreshed public sources.")
    now = now_utc()
    if now <= utc(weekend.race_session["date_end"]):
        raise ValueError("Awaiting the scheduled race end and verified final classification.")
    index, doc, pdf, text = weekend.official("result", now)
    published = utc(doc["published_utc"])
    if not utc(weekend.race["start_utc"]) < published <= utc(pdf.fetched_utc):
        raise ValueError("Final classification publication timestamp is inconsistent.")
    official_table = providers.fetch(weekend.base_results + "/race-result", refresh=True)
    names = classified_table(official_table, {"Pos.", "No.", "Time / Retired"})
    rows = classification(names, text)
    event = weekend.race["race_id"]
    records = providers.root / "results" / event
    source_refs = [capture.reference for capture in (index, pdf, official_table)]
    edition = digest(canonical({"document": doc, "pdf": pdf.sha256, "rows": rows}))
    path = records / (edition + ".json")
    if path.exists():
        prior = read_result(path, providers)
        return path, prior["record"]
    record = {"schema": "apex-official-result-v1", "race": weekend.race, "document": doc,
              "rows": rows, "sources": source_refs, "edition": edition, "reconciled_utc": now_utc().isoformat()}
    for previous in records.glob("*.json"):
        old = read_result(previous, providers)["record"]
        if old["document"]["number"] == doc["number"]:
            raise ValueError("A classification changed without an independently published new FIA document.")
    _save_sealed(path, record)
    return path, record


def read_result(path, providers):
    envelope = _load_sealed(path)
    r = envelope["record"]
    if r["schema"] != "apex-official-result-v1" or path.stem != r["edition"]:
        raise ValueError("Unknown official result envelope.")
    published = utc(r["document"]["published_utc"])
    if not utc(r["race"]["start_utc"]) < published <= utc(r["reconciled_utc"]):
        raise ValueError("Official result publication is inconsistent.")
    if any(utc(ref["fetched_utc"]) > utc(r["reconciled_utc"]) for ref in r["sources"]):
        raise ValueError("Official result references a later capture.")
    expected = digest(canonical({"document": r["document"], "pdf": r["sources"][1]["sha256"], "rows": r["rows"]}))
    if expected != r["edition"]:
        raise ValueError("Official result edition hash mismatch.")
    for ref in r["sources"]:
        providers.read_reference(ref)
    return envelope


def compare(forecast, result):
    saved = forecast["record"]["forecast"]
    if (saved["race"]["race_id"] != result["race"]["race_id"]
            or utc(saved["race"]["start_utc"]) != utc(result["race"]["start_utc"])):
        raise ValueError("Forecast and classification refer to different events.")
    roster = {int(n) for n in saved["driver_names"]}
    actual = {r["driver_number"]: r for r in result["rows"]}
    if len(actual) != len(result["rows"]) or not set(actual) <= roster:
        raise ValueError("Classification introduces unknown or ambiguous event driver IDs; needs review.")
    missing = roster - set(actual)
    if missing:
        raise ValueError("Classification omits saved entrant IDs without explicit disposition; needs review.")
    podium = [str(row["driver_number"]) for row in sorted(
        (r for r in actual.values() if r["position"] in (1, 2, 3)), key=lambda r: r["position"])]
    return {"event": saved["race"]["race_id"], "stage": saved["input_snapshot"]["stage"],
            "forecast": saved["picks"], "actual": podium, "hits": matched_picks(saved["picks"], podium),
            "saved_utc": forecast["record"]["saved_utc"], "result_edition": result["edition"]}


def performance(providers):
    scores, pending, errors = [], [], []
    first_by_stage = {}
    for path in sorted((providers.root / "forecasts").glob("*.json")):
        try:
            f = read_forecast(path, providers)
            s = f["record"]["forecast"]
            key = (s["race"]["race_id"], s["input_snapshot"]["stage"])
            order = (utc(f["record"]["saved_utc"]), path.name)
            if key not in first_by_stage or order < first_by_stage[key][0]:
                first_by_stage[key] = (order, f)
        except (OSError, ValueError, KeyError, TypeError) as exc:
            errors.append(f"{path.name}: {exc}")
    for (event, stage), (_, forecast) in sorted(first_by_stage.items()):
        try:
            candidates = [read_result(p, providers)["record"]
                          for p in (providers.root / "results" / event).glob("*.json")]
            if not candidates:
                pending.append({"event": event, "stage": stage})
                continue
            latest = max(candidates, key=lambda r: (utc(r["document"]["published_utc"]), r["document"]["number"]))
            scores.append(compare(forecast, latest))
        except (OSError, ValueError, KeyError, TypeError) as exc:
            errors.append(f"{event}/{stage}: {exc}")
    aggregate = {}
    for stage in sorted({r["stage"] for r in scores}):
        hits = [r["hits"] for r in scores if r["stage"] == stage]
        aggregate[stage] = {"events": len(hits), "mean_hits": sum(hits) / len(hits),
                            "exact_three": sum(h == 3 for h in hits)}
    return {"scores": scores, "pending": pending, "errors": errors, "aggregate": aggregate}
