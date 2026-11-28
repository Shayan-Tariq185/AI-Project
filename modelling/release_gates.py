"""Read-only release checks. Reports never confer Contract v2 approval."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import sys

import pandas as pd

from f1_dashboard.academic_forecast import validate_packet
from f1_dashboard.contracts import utc
from f1_dashboard.event_records import verify_captures
from f1_dashboard.event_sources import PublicSources
from modelling.historical_data import DATA, digest
from modelling.historical_experiments import OUTPUT, load_artifact
from modelling.historical_data import RF_FEATURES


def gate_report(packet=None, providers=None, *, model_dir=OUTPUT, handoff=None):
    checks = {}

    def check(key, run):
        try:
            detail = run()
        except (OSError, ValueError, KeyError, TypeError, ImportError) as exc:
            checks[key] = {"state": "FAIL", "detail": str(exc)}
        else:
            checks[key] = {"state": "PASS", "detail": detail}

    def source_hashes():
        manifest = json.loads((DATA / "manifest.json").read_text(encoding="utf-8"))
        if any(digest(DATA / name) != value for name, value in manifest.items()):
            raise ValueError("Historical source digest mismatch.")
        return {"files": len(manifest), "manifest_sha256": digest(DATA / "manifest.json")}

    check("historical_source_integrity", source_hashes)
    for stage in (*RF_FEATURES, "lap"):
        check("academic_model_" + stage, lambda stage=stage: _academic_model(model_dir, stage))
    packet_checks = ("academic_packet_schema_and_no_targets", "academic_source_bytes_and_lineage",
                     "academic_publication_and_capture_cutoff", "academic_roster_and_grid")
    if packet is None:
        checks.update({key: {"state": "UNKNOWN", "detail": "No prospective provider packet available."}
                       for key in packet_checks})
    else:
        def frame():
            return validate_packet(packet, packet["stage"], prospective=True, now=utc(packet["cutoff_utc"]))

        check(packet_checks[0], lambda: {"feature_order": list(frame().columns)})
        check(packet_checks[1], lambda: _lineage(packet, providers or PublicSources(offline=True)))
        check(packet_checks[2], lambda: _times(packet, frame))
        check(packet_checks[3], lambda: {
            "entrants": len(frame()), "declared_roster": packet["entrant_numbers"],
            "grid_stage": packet["stage"] == "post_grid",
            "pit_lane": int(frame()["pit_lane"].sum()) if packet["stage"] == "post_grid" else None,
        })
    if handoff:
        check("contract_v2_handoff_checks", lambda: _handoff(Path(handoff)))
    else:
        checks["contract_v2_handoff_checks"] = {"state": "UNKNOWN", "detail": "No reviewed V2 handoff supplied."}
    v2 = Path(__file__).resolve().parent / "artifacts" / "v2"
    for stage, relative in {**{name: f"podium/{name}.joblib" for name in RF_FEATURES},
                            "lap": "lap_time/linear_regression.joblib"}.items():
        path = v2 / relative
        if path.is_file():
            check("contract_v2_model_" + stage, lambda path=path, stage=stage: _v2_model(path, stage))
        else:
            checks["contract_v2_model_" + stage] = {
                "state": "FAIL", "detail": f"Required production artifact absent: artifacts/v2/{relative}"}
    checks["independent_authorized_signoff"] = {"state": "REQUIRES REVIEW",
        "detail": "M2 must verify raw field lineage, publication revisions, identities, grid disposition, clean-lap rules and carry out authorized signoff. This report supplies no approval."}
    return {"schema": "apex-release-gates-v1", "generated_utc": datetime.now(timezone.utc).isoformat(),
            "production_state": "UNAPPROVED", "checks": checks}


def _academic_model(model_dir, stage):
    _, meta = load_artifact(model_dir, stage)
    return {"schema": meta["schema"], "feature_order": meta["features"],
            "model_sha256": meta["hashes"]["model.joblib"]}


def _lineage(packet, providers):
    verify_captures(packet, providers)
    return {section: {"capture_sha256": proof["capture"]["sha256"],
                      "companion_sha256": [ref["sha256"] for ref in proof["companions"]]}
            for section, proof in packet["sources"].items()}


def _times(packet, frame):
    frame()
    return {"cutoff_utc": packet["cutoff_utc"],
            "explicit_publications": {section: proof["published_utc"]
                                      for section, proof in packet["sources"].items()
                                      if proof["published_utc"] is not None},
            "capture_only": [section for section, proof in packet["sources"].items()
                             if proof["published_utc"] is None]}


def _m3_imports():
    folder = str(Path(__file__).resolve().parent)
    if folder not in sys.path:
        sys.path.insert(0, folder)
    import m3
    import lap_model
    import lap_handoff
    return m3, lap_model, lap_handoff


def _v2_model(path, stage):
    m3, lap_model, _ = _m3_imports()
    if stage == "lap":
        metadata = lap_model._metadata(path)
        lap_model._load(path, metadata)
    else:
        metadata = m3._metadata(path, stage)
        m3._load_model(path, stage)
    return {"version": metadata["model_version"], "sha256": digest(path)}


def _handoff(path):
    m3, lap_model, lap_handoff = _m3_imports()
    doc = json.loads(path.read_text(encoding="utf-8-sig"))
    if doc["task"] == "lap_time":
        package = lap_handoff.load_package(path)
        rows = package["single"]("features").copy()
        rows.attrs.update(mode="historical", m2_handoff_path=str(path))
        rows = lap_model.validate(rows)
        labels = lap_model.validate_labels(package["single"]("labels"), rows.example_id)
        lap_handoff.historical(rows, lap_model.INPUT_COLUMNS, labels=labels, require_all=True)
        return {"task": "lap_time", "handoff_id": doc["handoff_id"], "feature_rows": len(rows)}
    if doc["task"] != "podium":
        raise ValueError("Unsupported Contract v2 handoff task.")
    features, = [f for f in doc["files"] if f["role"] == "features"]
    selected = (path.parent / features["relative_path"]).resolve()
    if not selected.is_relative_to(path.parent.resolve()) or digest(selected) != features["sha256"]:
        raise ValueError("Unsafe or invalid handoff feature reference.")
    rows = pd.read_csv(selected, float_precision="round_trip")
    stage = doc["stage_or_mode"]
    rows.attrs["m2_handoff_path"] = str(path)
    # Existing verify validates exact matches, reviewed lineage and cutoff evidence.
    m3.verify_handoff(rows, stage, m3.features(stage))
    return {"task": "podium", "stage": stage, "handoff_id": doc["handoff_id"], "feature_rows": len(rows)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--packet", type=Path)
    parser.add_argument("--cache", type=Path)
    parser.add_argument("--handoff", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    packet = json.loads(args.packet.read_text(encoding="utf-8")) if args.packet else None
    report = gate_report(packet, PublicSources(args.cache, offline=True), handoff=args.handoff)
    text = json.dumps(report, indent=2) + "\n"
    if args.output:
        args.output.write_text(text, encoding="utf-8")
    else:
        print(text)


if __name__ == "__main__":
    main()
