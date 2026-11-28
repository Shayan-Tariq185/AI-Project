"""Build a post-qualifying review packet. Never grant approval or fit a model."""
import argparse
from html import unescape
import json
from pathlib import Path
import re
from types import SimpleNamespace
from urllib.parse import quote

import pandas as pd

from build_2024_handoffs import EVENTS, FIA, csv_file, json_file, qualifying_weather, read
from development_podium import evidence_rows, publication_upper_bound
from lap_handoff import LINEAGE
from m3 import features as stage_features, validate
from podium_handoff import IDENTITY, KEYS, TARGET, sha256
from review_2024_fia import ROUNDS, cache_file, milliseconds

TIMED_ROW = re.compile(r"^\s*\d{1,2}[ \t]+(\d{1,2})[ \t]+[A-Z].*$", re.M)
DURATION = re.compile(r"\b\d+:\d{2}\.\d{3}\b")


def timed_table(text):
    rows = {}
    for match in TIMED_ROW.finditer(text):
        car = int(match[1])
        times = [milliseconds(value) for value in DURATION.findall(match[0])]
        if times:
            if car in rows:
                raise ValueError(f"Duplicate FIA timed row: {car}")
            rows[car] = times
    return rows


def practice_document(cache, country, name, fetch=False):
    event = EVENTS[country]
    index = cache / (event.replace("%20", " ") + ".html")
    rows = re.findall(r'<li class="document-row[^>]*>(.*?)</li>', index.read_text(encoding="utf-8"), re.S)
    row, = [r for r in rows if re.search(
        rf'field-item even">(?:Doc \d+ - )?P{name[-1]} Classification</div>', r)]
    link = re.search(r'<a href="([^"]+)', row)[1]
    date, zone = re.search(r'date-display-single">([^<]+)</span>\s*([A-Z]+)', row).groups()
    pdf = cache / f"{country}-practice.pdf"
    text = pdf.with_suffix(".txt")
    url = "https://www.fia.com" + quote(unescape(link), safe="/%")
    if fetch:
        cache_file(pdf, url)
        if not text.exists():
            from pypdf import PdfReader

            text.write_text("\n".join(page.extract_text(extraction_mode="layout")
                                      for page in PdfReader(pdf).pages), encoding="utf-8")
    return text.read_text(encoding="utf-8"), {
        "url": url,
        "pdf_sha256": sha256(pdf), "layout_text_sha256": sha256(text),
        "index_sha256": sha256(index), "index_url": FIA + event + "%20Grand%20Prix",
        "displayed_published_date": date, "displayed_timezone_token": zone,
    }


def load_inputs(source, api, race, index):
    rid = race["race_id"]
    country = rid[5:-3]
    session = race["source_session_keys"]
    new = country in ROUNDS
    base = api / str(ROUNDS[country]) if new else source / "data" / rid.removesuffix("_gp") / "raw"
    records = {}
    references = {}

    def load(kind, endpoint, key):
        name = f"{endpoint}_{key}.json" if new else f"{endpoint}_session_key-{key}.json"
        path = base / name
        relative = path.name if new else path.relative_to(source).as_posix()
        entry, = [item for item in index if item["file"] == relative]
        if sha256(path) != entry["sha256"]:
            raise ValueError(f"Source hash mismatch: {path}")
        records[kind] = read(path)
        references[kind] = entry

    for kind, endpoint, key in [
        ("qualifying_drivers", "drivers", session["qualifying"]),
        ("qualifying_classification", "session_result", session["qualifying"]),
        ("qualifying_weather", "weather", session["qualifying"]),
        ("qualifying_control", "race_control", session["qualifying"]),
        ("practice_laps", "laps", session["practice"]),
        ("practice_control", "race_control", session["practice"]),
        ("race_result", "session_result", session["race"]),
    ]:
        load(kind, endpoint, key)
    name = "jolpica_qualifying.json" if new else next((base / "jolpica").glob("*qualifying.json.json")).name
    path = base / name if new else base / "jolpica" / name
    relative = path.name if new else path.relative_to(source).as_posix()
    entry, = [item for item in index if item["file"] == relative]
    if sha256(path) != entry["sha256"]:
        raise ValueError(f"Jolpica hash mismatch: {path}")
    records["jolpica_qualifying"] = read(path)["MRData"]["RaceTable"]["Races"][0]["QualifyingResults"]
    references["jolpica_qualifying"] = entry
    return records, references


def build(packets, source, api, fia, output, fetch_practice=False):
    _, _, official, original_digest = evidence_rows(packets, fia)
    stage = packets / "post_qualifying"
    h = read(stage / "handoff.json")
    table = pd.read_csv(stage / "features.csv")
    labels = pd.read_csv(stage / "labels.csv")
    crosswalk = pd.read_csv(stage / "crosswalk.csv")
    docs = pd.read_csv(packets / "audit/fia_document_index.csv")
    source_index = {row["race_id"]: row["sources"] for row in read(stage / "sources.json")["races"]}
    details, snapshots, decisions, lineage = {}, [], [], []
    for race in h["races"]:
        rid = race["race_id"]
        country = rid[5:-3]
        raw, refs = load_inputs(source, api, race, source_index[rid])
        q_doc, = docs.loc[docs.race_id.eq(rid) & docs.kind.eq("qualifying")].itertuples(index=False)
        fia_q = timed_table((fia / q_doc.cache_name).with_suffix(".txt").read_text(encoding="utf-8"))
        practice_name = "Practice 1" if country in ("china", "austria") else "Practice 3"
        text, practice_doc = practice_document(fia, country, practice_name, fetch_practice)
        fia_p = timed_table(text)
        q_times = {n: min(values) for n, values in fia_q.items()}
        p_times = {n: values[0] for n, values in fia_p.items()}
        candidates = table[table.race_id.eq(rid)].copy()
        if set(candidates.driver_number.dropna()) != {d["driver_number"] for d in raw["qualifying_drivers"]}:
            raise ValueError(f"OpenF1 qualifying roster mismatch: {rid}")
        q_by_car = {r["driver_number"]: r for r in raw["qualifying_classification"]}
        j_by_car = {int(r["number"]): r for r in raw["jolpica_qualifying"]}
        expected_labels = {r["driver_number"] for r in raw["race_result"]
                           if r["position"] is not None and r["position"] <= 3}
        actual_labels = set(labels.loc[labels.race_id.eq(rid) & labels[TARGET].eq(1), "driver_number"])
        if actual_labels != expected_labels:
            raise ValueError(f"OpenF1 label mismatch: {rid}")
        q_weather = qualifying_weather(raw["qualifying_weather"], raw["qualifying_control"])
        for field, value in q_weather.items():
            if not (candidates[field] - value).abs().le(1e-9).all():
                raise ValueError(f"Stale weather aggregate: {rid}/{field}")
        q_windows = {message: [pd.Timestamp(r["date"]) for r in raw["qualifying_control"] if r["message"] == message]
                     for message in ("SESSION STARTED", "SESSION FINISHED")}
        first, last = min(q_windows["SESSION STARTED"]), max(q_windows["SESSION FINISHED"])
        eligible_weather = [i for i, r in enumerate(raw["qualifying_weather"], 1)
                            if first <= pd.Timestamp(r["date"]) <= last]
        p_end = min(pd.Timestamp(r["date"]) for r in raw["practice_control"]
                    if r["message"] in ("CHEQUERED FLAG", "SESSION FINISHED"))
        p_matches = {}
        for i, row in enumerate(raw["practice_laps"], 1):
            car = row["driver_number"]
            duration = row.get("lap_duration")
            if (car in p_times and duration is not None and round(duration * 1000) == p_times[car]
                    and row.get("date_start") and pd.Timestamp(row["date_start"]) < p_end
                    and row.get("is_pit_out_lap") is False
                    and all((row.get(f"duration_sector_{k}") or 0) > 0 for k in (1, 2, 3))):
                p_matches.setdefault(car, []).append(i)
        q_best = min(q_times.values())
        p_best = min(p_times.values())
        if not any(p_times[car] == p_best for car in p_matches):
            p_matches = {}
        q_matched = {}
        excluded = set(official[rid]["unclassified_car_numbers"])
        for n in candidates.driver_number:
            duration = q_by_car.get(n, {}).get("duration") or []
            if not isinstance(duration, list):
                duration = [duration]
            of = {round(v * 1000) for v in duration if isinstance(v, (float, int)) and v > 0}
            jol = {milliseconds(j_by_car.get(n, {}).get(seg, "")) for seg in ("Q1", "Q2", "Q3")}
            if n not in excluded and n in q_times and (q_times[n] in of or q_times[n] in jol):
                q_matched[int(n)] = dict(fia_best_ms=q_times[n],
                                         openf1_classification_matches=q_times[n] in of,
                                         jolpica_classification_matches=q_times[n] in jol)
        if not any(q_times[car] == q_best for car in q_matched):
            q_matched.clear()
        for field, matched, times, best in (
            ("qualifying_gap_seconds", q_matched, q_times, q_best),
            ("practice_gap_seconds", p_matches, p_times, p_best),
        ):
            old = candidates[field]
            new = candidates.driver_number.map({n: (times[n] - best) / 1000 for n in matched})
            changed = ~((old - new).abs().le(1e-9) | (old.isna() & new.isna()))
            candidates[field] = new
            for n, x, y in zip(candidates.loc[changed, "driver_number"], old[changed], new[changed], strict=True):
                decisions.append(dict(race_id=rid, driver_number=n, field=field,
                                      previous=x, candidate=y, decision="Source-matched" if pd.notna(y) else "Quarantine field"))
        practice_bound = publication_upper_bound(SimpleNamespace(**practice_doc))
        details[rid] = {
            "source_cache": "expansion API cache" if country in ROUNDS else "extracted M2 archive",
            "sources": refs, "fia": official[rid], "practice_document": practice_doc,
            "practice_session": practice_name, "practice_control_end_utc": p_end.isoformat(),
            "practice_publication_upper_bound_utc": practice_bound.isoformat(),
            "qualifying_weather_rows_1_based": eligible_weather,
            "qualifying_weather_observation_window_utc": [first.isoformat(), last.isoformat()],
            "qualifying_best_ms": q_best, "practice_best_ms": p_best,
            "qualifying_timing_source_matches": q_matched,
            "practice_timing_source_rows": p_matches,
            "practice_unmatched_cars": sorted(set(candidates.driver_number) - p_matches.keys()),
            "qualifying_unmatched_classified_cars": sorted(set(candidates.driver_number) - excluded - q_matched.keys()),
            "confirmed_forecast_cutoff_utc": None,
        }
        snapshots.append(validate(candidates, "post_qualifying")[IDENTITY + stage_features("post_qualifying")])
        for n in candidates.driver_number:
            for field in IDENTITY + stage_features("post_qualifying") + [TARGET]:
                sources = {
                    "race_id": ("fia",), "driver_number": ("qualifying_drivers", "fia"),
                    "driver_name": ("qualifying_drivers",),
                    "qualifying_position": ("qualifying_classification", "fia"),
                    "qualifying_gap_seconds": ("qualifying_timing_source_matches", "qualifying_best_ms"),
                    "practice_gap_seconds": ("practice_timing_source_rows", "practice_best_ms", "practice_document"),
                    TARGET: ("race_result", "fia"),
                }.get(field, ("qualifying_weather_rows_1_based", "qualifying_weather_observation_window_utc"))
                lineage.append(dict(task="podium", row_key=json.dumps(dict(race_id=rid, driver_number=int(n))),
                                    field_name=field, selected_source="derived", derived_from=json.dumps(sources),
                                    review_status="unresolved",
                                    resolution_notes="Candidate value or quarantined field. See same-race and same-car source anchors."))
    output.mkdir(parents=True, exist_ok=False)
    source_table = {"input_handoff_sha256": original_digest, "races": details}
    path = output / "source_evidence.json"
    json_file(path, source_table)
    digest = sha256(path)
    for row in lineage:
        key = json.loads(row["row_key"])
        row["source_record_refs"] = json.dumps([dict(
            source="derived", relative_path=path.name, sha256=digest,
            record_key=json.dumps({**key, "anchors": json.loads(row["derived_from"])}))])
    candidate = pd.concat(snapshots, ignore_index=True).astype({
        "driver_number": "int64", "qualifying_position": "Int64", "qualifying_rainfall": "Int64",
    })
    quality = {"unresolved_issues": [
        "Actual production cutoff, identity and cutoff-eligible roster need M2 attestation",
        "Qualifying weather publication is unproven",
        "Practice lap validity and timing-source gaps require disposition",
        "Null gaps require reviewed absence or supported source",
        "Per-field availability, raw anchors and reviewer signoff pending"],
        "candidate_rows": len(candidate), "candidate_weekends": len(details), "approved_weekends": 0,
        "quarantined_weekends": list(details)}
    payload = {
        "features.csv": ("features", candidate), "labels.csv": ("labels", labels),
        "crosswalk.csv": ("crosswalk", crosswalk), "lineage.csv": ("lineage", pd.DataFrame(lineage, columns=LINEAGE)),
        "source_evidence.json": ("metadata", source_table), "quality.json": ("metadata", quality),
        "field_changes.csv": ("metadata", pd.DataFrame(decisions, columns=[*KEYS, "field", "previous", "candidate", "decision"])),
    }
    files = []
    for name, (role, value) in payload.items():
        path = output / name
        if isinstance(value, pd.DataFrame):
            csv_file(path, value)
        elif name != "source_evidence.json":
            json_file(path, value)
        table = pd.read_csv(path) if name.endswith(".csv") else pd.DataFrame([value])
        files.append(dict(role=role, relative_path=name, sha256=sha256(path),
                          row_count=len(table), ordered_columns=list(table)))
    json_file(output / "handoff.json", {
        **h, "handoff_id": "M2-2024-QUALIFYING-RELEASE-REVIEW-DRAFT", "files": files,
        "review_status": "unresolved", "reviewer": "", "reviewed_at_utc": None, "approved_for_modeling": False,
    })


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("packets", "source", "api", "fia", "output"):
        parser.add_argument(f"--{name}", required=True, type=Path)
    parser.add_argument("--fetch-practice", action="store_true", help="Cache missing FIA practice PDFs and extract with pypdf")
    args = parser.parse_args()
    if any(args.output.resolve().is_relative_to(root.resolve())
           for root in (args.packets, args.source, args.api, args.fia)):
        parser.error("Keep the review output outside the input directories")
    build(args.packets, args.source, args.api, args.fia, args.output, args.fetch_practice)
