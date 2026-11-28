"""Index FIA decisions and compare historical race-control and publication anchors."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from html import unescape
from pathlib import Path
import re
from urllib.parse import quote
from urllib.request import Request, urlopen

import pandas as pd

from audit_2024_evidence import control_records, get_raw
from build_2024_handoffs import EVENTS, FIA, HISTORICAL_PIT_LANE, csv_file, read, report
from podium_handoff import sha256

CATEGORIES = {
    "qualifying": "final qualifying classification",
    "grid": "final starting grid",
    "race": "final race classification",
    "deletion": "qualifying deleted lap times",
}
ROUNDS = {"austria": 11, "great_britain": 12, "belgium": 14, "singapore": 18}


def decision_records(path, event):
    page = path.read_text(encoding="utf-8")
    for row in re.findall(r'<li class="document-row[^>]*>(.*?)</li>', page, re.S):
        title = unescape(" ".join(re.findall(r'field-item even">([^<]+)</div>', row)))
        if re.search(r"Formula [23]|\bF[23]\b|Sprint|Porsche", title, re.I):
            continue
        kinds = [key for key, value in CATEGORIES.items() if value in title.lower()]
        if not kinds:
            continue
        link = re.search(r'<a href="([^"]+)', row)
        stamp = re.search(r'date-display-single">([^<]+)</span>\s*([A-Z]+)', row)
        yield dict(kind=kinds[0], title=title,
                   document_url=("https://www.fia.com" + quote(unescape(link[1]), safe="/%")
                                 if link else None),
                   displayed_published_date=stamp[1] if stamp else None,
                   displayed_timezone_token=stamp[2] if stamp else None,
                   index_url=FIA + event + "%20Grand%20Prix",
                   index_sha256=sha256(path))


def cache_file(path, url):
    if not path.exists():
        with urlopen(Request(url, headers={"User-Agent": "AI2002 evidence review"}), timeout=24) as r:
            body = r.read()
        path.write_bytes(body)


def archives(cache, download):
    records = []
    cache.mkdir(parents=True, exist_ok=True)
    for country, event in EVENTS.items():
        path = cache / (event.replace("%20", " ") + ".html")
        if download:
            cache_file(path, FIA + event + "%20Grand%20Prix")
        rows = list(decision_records(path, event))
        for i, row in enumerate(rows, 1):
            row.update(race_id=f"2024_{country}_gp", cache_name=f"{country}-{i}.pdf")
        records.extend(rows)
    if download:
        def fetch(row):
            if row["document_url"]:
                try:
                    cache_file(cache / row["cache_name"], row["document_url"])
                except OSError as exc:
                    row["fetch_error"] = str(exc)

        with ThreadPoolExecutor(max_workers=3) as pool:
            list(pool.map(fetch, records))
    for row in records:
        path = cache / row["cache_name"]
        row["pdf_sha256"] = sha256(path) if path.exists() else None
    return records


def timeline(source, api_cache, evidence):
    rows = []
    for country in EVENTS:
        rid = f"2024_{country}_gp"
        if country in ROUNDS:
            directory = api_cache / str(ROUNDS[country])
            sessions = read(directory / "sessions_2024.json")
            q, = [s for s in sessions if s["session_name"] == "Qualifying"]
            race, = [s for s in sessions if s["session_name"] == "Race"]
            control = directory / f"race_control_{q['session_key']}.json"
        else:
            directory = source / "data" / f"2024_{country}"
            info = report(directory)
            q, race = info["qualifying_session"], info["race_session"]
            control = directory / "raw" / f"race_control_session_key-{q['session_key']}.json"
        messages = read(control)
        q_ends = control_records(messages, "SESSION FINISHED")
        q_starts = control_records(messages, "SESSION STARTED")
        for stage, kind in (("post_qualifying", "qualifying"), ("post_grid", "grid")):
            docs = [doc for doc in evidence if doc["race_id"] == rid and doc["kind"] == kind]
            rows.append(dict(race_id=rid, stage=stage, control_sha256=sha256(control),
                             first_q_started_utc=min(t for _, t in q_starts).isoformat(),
                             final_q_finished_utc=max(t for _, t in q_ends).isoformat(),
                             final_finish_control_row=max(q_ends, key=lambda pair: pair[1])[0],
                             scheduled_q_end_utc=q["date_end"], scheduled_race_start_utc=race["date_start"],
                             archive_publication_labels="; ".join(
                                 f"{d['displayed_published_date']} {d['displayed_timezone_token']}" for d in docs),
                             official_documents="; ".join(d["document_url"] for d in docs if d["document_url"]),
                             verified_stage_cutoff_utc=None,
                             blocker="Confirm publication clock, archive revision, field availability and eligible roster"))
    return pd.DataFrame(rows).sort_values(["scheduled_race_start_utc", "stage"])


def classification(text):
    rows = {}
    for place, car in re.findall(r"^\s*(\d{1,2})[ \t]+(\d{1,2})[ \t]+[A-Z]", text, re.M):
        rows.setdefault(int(place), set()).add(int(car))
    return rows


def milliseconds(value):
    if not re.fullmatch(r"\d+:\d{2}\.\d{3}", value):
        return None
    minute, rest = value.split(":")
    sec, ms = rest.split(".")
    return (int(minute) * 60 + int(sec)) * 1000 + int(ms)


def review_rows(source, cache, output, evidence):
    docs = {}
    deleted = {}
    official_pattern = re.compile(
        r"^\s*\d+[ \t]+\d+[ \t]+(\d+)[ \t]+.+?[ \t]+"
        r"(\d{2}:\d{2}:\d{2})[ \t]+(\d+:\d{2}\.\d{3}|PIT|OUT LAP)\b", re.M
    )
    for doc in evidence:
        pdf = cache / doc["cache_name"]
        extracted = pdf.with_suffix(".txt")
        text = extracted.read_text(encoding="utf-8") if extracted.is_file() else ""
        key = (doc["race_id"], doc["kind"])
        docs.setdefault(key, []).append((doc, text))
        if doc["kind"] == "deletion":
            for car, clock, duration in official_pattern.findall(text):
                deleted.setdefault((doc["race_id"], int(car), clock), []).append((duration, doc))
    event_table = pd.read_csv(output / "qualifying_event_investigation.csv", keep_default_na=False)
    details = []
    lap_cache = {}
    for row in event_table.to_dict("records"):
        rid = row["race_id"]
        clock = re.findall(r"\b\d{2}:\d{2}:\d{2}\b", row["message"])
        car = str(row["driver_number"])
        anchors = deleted.get((rid, int(car), clock[-1]), []) if car.isdigit() and clock else []
        expected = milliseconds(str(row["reported_lap_time"]))
        if rid not in lap_cache:
            directory = source / "data" / rid.removesuffix("_gp")
            lap_cache[rid] = get_raw(directory, "laps", row["session_key"])
        possible = [i for i, lap in enumerate(lap_cache[rid], 1)
                    if str(lap["driver_number"]) == car and expected is not None
                    and lap["lap_duration"] is not None and round(lap["lap_duration"] * 1000) == expected]
        reported = row["matched_lap_duration_s"]
        indexed_conflict = expected is not None and row["matched_lap_rows"] == 1 and (
            reported == "" or round(float(reported) * 1000) != expected)
        official_match = bool(anchors) and (
            expected is None or any(milliseconds(duration) == expected for duration, _ in anchors))
        if indexed_conflict:
            status = "error"
        elif official_match and expected is None:
            status = "informational"  # Official PIT / OUT LAP entry has no timed lap to join.
        elif official_match and len(possible) == 1:
            status = "evidenced_resolved"
        else:
            status = "unresolved"
        details.append({**row, "evidence_class": status, "duration_join_conflict": indexed_conflict,
                        "same_driver_exact_duration_raw_rows": ";".join(map(str, possible)),
                        "fia_car_clock_match": bool(anchors), "fia_decision_corroborates": official_match,
                        "fia_document_urls": ";".join(dict.fromkeys(doc["document_url"] for _, doc in anchors)),
                        "fia_document_hashes": ";".join(dict.fromkeys(doc["pdf_sha256"] for _, doc in anchors))})
    csv_file(output / "qualifying_event_review.csv", pd.DataFrame(details))

    issues = pd.read_csv(output / "issue_investigation.csv", keep_default_na=False)
    labels = pd.read_csv(output.parent / "post_grid" / "labels.csv")
    features = pd.read_csv(output.parent / "post_qualifying" / "features.csv")
    comparisons = []
    for race, group in labels.groupby("race_id"):
        final_docs = docs.get((race, "race"), [])
        top = set(group.loc[group.is_podium_actual.eq(1), "driver_number"])
        positions = [classification(text) for _, text in final_docs if text]
        corroborated = bool(positions) and all(
            all(len(table.get(place, [])) == 1 for place in (1, 2, 3))
            and set().union(*(table[place] for place in (1, 2, 3))) == top for table in positions)
        qualifying = [classification(text) for _, text in docs.get((race, "qualifying"), []) if text]
        group = features[features.race_id.eq(race)]
        mismatches = sorted(int(row.driver_number) for row in group.itertuples()
                            if pd.notna(row.qualifying_position) and qualifying
                            and any(table.get(int(row.qualifying_position)) != {row.driver_number}
                                    for table in qualifying))
        comparisons.append(dict(race_id=race, candidate_podium_cars=";".join(map(str, sorted(top))),
                                fia_final_podium_matches=corroborated,
                                fia_classified_position_conflict_cars=";".join(map(str, mismatches))))
    csv_file(output / "fia_classification_comparison.csv", pd.DataFrame(comparisons))
    podium_matches = {item["race_id"]: item["fia_final_podium_matches"] for item in comparisons}
    event_class = {row["issue_id"]: row["evidence_class"] for row in details}
    classes = []
    for row in issues.itertuples():
        if row.issue_id in event_class:
            status = event_class[row.issue_id]
        elif (row.category == "GRID" and row.race_id in HISTORICAL_PIT_LANE) or row.category == "WEATHER" or (row.race_id == "2024_monaco_gp" and row.category == "QUALIFYING"):
            status = "error"
        elif row.category == "ENTRANTS" and row.race_id == "2024_australia_gp":
            status = "evidenced_resolved"
        elif row.category == "LABELS" and podium_matches[row.race_id]:
            status = "evidenced_resolved"
        elif row.category == "ENTRANTS":
            status = "informational"
        else:
            status = "unresolved"
        classes.append(status)
    issues["evidence_class"] = classes
    issues["fia_document_urls"] = [";".join(d["document_url"] for kind in CATEGORIES
                                              for d, _ in docs.get((rid, kind), []) if d["document_url"])
                                       for rid in issues.race_id]
    csv_file(output / "podium_issue_review.csv", issues)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("source", "api-cache", "fia-cache", "output"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    parser.add_argument("--download", action="store_true")
    parser.add_argument("--compare", action="store_true")
    parser.add_argument("--extract", action="store_true", help="Extract cached PDF tables with pypdf")
    args = parser.parse_args()
    if any(p.resolve().is_relative_to(args.source.resolve()) for p in (args.fia_cache, args.output)):
        parser.error("Cache and output must be outside extracted source")
    args.output.mkdir(parents=True, exist_ok=True)
    evidence = archives(args.fia_cache, args.download)
    csv_file(args.output / "fia_document_index.csv", pd.DataFrame(evidence))
    csv_file(args.output / "stage_cutoff_evidence.csv", timeline(args.source, args.api_cache, evidence))
    if args.extract:
        from pypdf import PdfReader

        for document in evidence:
            pdf = args.fia_cache / document["cache_name"]
            if pdf.is_file():
                text = "\n".join(page.extract_text(extraction_mode="layout") for page in PdfReader(pdf).pages)
                pdf.with_suffix(".txt").write_text(text, encoding="utf-8", newline="\n")
    if args.compare:
        review_rows(args.source, args.fia_cache, args.output, evidence)
