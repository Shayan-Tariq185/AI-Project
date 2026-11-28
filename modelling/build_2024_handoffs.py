"""Build unapproved Contract v2 podium packets from cached historical evidence."""
import argparse
import json
from pathlib import Path

import pandas as pd

import m3
from openf1_prototype import IDENTITY, pace
from podium_handoff import KEYS, TARGET, sha256
from lap_handoff import LINEAGE

ROOT = Path(__file__).resolve().parent
FIA = ("https://www.fia.com/documents/championships/fia-formula-one-world-championship-14/"
       "season/season-2024-2043/event/")
EVENTS = dict(zip(
    ("australia", "bahrain", "canada", "china", "japan", "monaco", "saudi_arabia", "spain",
     "austria", "great_britain", "belgium", "singapore"),
    ("Australian", "Bahrain", "Canadian", "Chinese", "Japanese", "Monaco", "Saudi%20Arabian",
     "Spanish", "Austrian", "British", "Belgian", "Singapore"), strict=True))


# Non-slot starts and one conflicting back-of-grid assignment from FIA final grids.
HISTORICAL_PIT_LANE = {
    "2024_australia_gp": (24,),
    "2024_china_gp": (2,),
    "2024_canada_gp": (24, 77),
    "2024_spain_gp": (23,),
}


FIA_GRID = {
    "austria": ({24: None}, "Austrian"),
    "great_britain": ({11: None, 10: 19}, "British"),
    "belgium": ({}, "Belgian"),
    "singapore": ({}, "Singapore"),
}


def read(path):
    return json.loads(path.read_bytes())


def report(directory):
    for name in ("quality_report.json", "offline_quality_report.json", "report.json", "offline_report.json"):
        if (path := directory / name).is_file():
            return read(path)
    return {}


def json_file(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8", newline="\n")


def csv_file(path, value):
    value.to_csv(path, index=False, lineterminator="\n")


def qualifying_weather(weather, control):
    """Measure qualifying weather within the observed race-control window."""
    markers = {name: [pd.Timestamp(row["date"]) for row in control if row["message"] == name]
               for name in ("SESSION STARTED", "SESSION FINISHED")}
    starts, ends = markers.values()
    if not starts or not ends or min(starts) >= max(ends):
        raise ValueError("Normal qualifying race control has no usable start/finish window")
    table = pd.DataFrame(weather)
    observed = pd.to_datetime(table.date, utc=True, format="mixed")
    matched = table.loc[observed.between(min(starts), max(ends))]
    rain = matched.rainfall.dropna()
    return {
        "qualifying_air_temp_c": matched.air_temperature.median(),
        "qualifying_track_temp_c": matched.track_temperature.median(),
        "qualifying_rainfall": int(rain.gt(0).any()) if not rain.empty else None,
    }


def new_race(cache, country):
    files = {p.stem: read(p) for p in cache.glob("*.json")}
    sessions = files["sessions_2024"]
    race, = [s for s in sessions if s["session_name"] == "Race"]
    q, = [s for s in sessions if s["meeting_key"] == race["meeting_key"]
          and s["session_name"] == "Qualifying"]
    practice = max((s for s in sessions if s["meeting_key"] == race["meeting_key"]
                    and s["session_type"] == "Practice" and s["date_end"] < q["date_start"]),
                   key=lambda s: s["date_end"])
    qk, pk, rk = (s["session_key"] for s in (q, practice, race))
    j_race, = files["jolpica_results"]["MRData"]["RaceTable"]["Races"]
    j_q, = files["jolpica_qualifying"]["MRData"]["RaceTable"]["Races"]
    if j_race["date"] != race["date_start"][:10] or j_q["date"] != j_race["date"]:
        raise ValueError("OpenF1 and Jolpica selected different weekends")
    results = {int(r["number"]): r for r in j_race["Results"]}
    q_rows = {int(r["number"]): r for r in j_q["QualifyingResults"]}
    open_q = {r["driver_number"]: r for r in files[f"session_result_{qk}"]}
    open_grid = {r["driver_number"]: r["position"] for r in files[f"starting_grid_{qk}"]}
    top3 = {n: int(r["position"]) for n, r in results.items() if int(r["position"]) <= 3}
    open_top3 = {r["driver_number"]: r["position"] for r in files[f"session_result_{rk}"]
                 if r["position"] is not None and r["position"] <= 3}
    entrants = files[f"drivers_{qk}"]
    nums = {r["driver_number"] for r in entrants}
    if len(entrants) != len(nums) or len(top3) != 3 or top3 != open_top3 or nums != results.keys() or nums != q_rows.keys():
        raise ValueError("Incomplete or conflicting entry/classification evidence")

    def seconds(value):
        minute, second = value.split(":")
        return int(minute) * 60 + float(second)

    best = {n: min(times) for n, row in q_rows.items()
            if (times := [seconds(row[k]) for k in ("Q1", "Q2", "Q3") if row.get(k)])}
    pp = pace(files[f"laps_{pk}"])
    weather = qualifying_weather(files[f"weather_{qk}"], files[f"race_control_{qk}"])
    race_id = f"2024_{country}_gp"
    rows, identities, conflicts = [], {}, []
    official_grid, event = FIA_GRID[country]
    for driver in entrants:
        n = driver["driver_number"]
        classified = int(q_rows[n]["position"])
        position = classified if open_q.get(n, {}).get("position") == classified else None
        if position is None:
            conflicts.append(f"Car {n} qualifying position differs across sources")
        grid = int(results[n]["grid"])
        if not grid or open_grid.get(n) != grid:
            conflicts.append(f"Car {n} grid OpenF1={open_grid.get(n)}, Jolpica={grid}")
            grid = None
        if n in official_grid:
            grid = official_grid[n]
            conflicts.append(f"Car {n}: FIA final grid {'pit-lane start' if grid is None else f'slot {grid}'}")
        rows.append(dict(race_id=race_id, driver_number=n, driver_name=driver["full_name"],
                         qualifying_position=position,
                         qualifying_gap_seconds=round(best[n] - min(best.values()), 3) if n in best else None,
                         practice_gap_seconds=pp.get(n),
                         grid_position=grid, is_podium_actual=int(n in top3), **weather))
        identities[n] = results[n]["Driver"]["driverId"]
    data = pd.DataFrame(rows).sort_values("driver_number")
    source = [{"url": r["url"], "retrieved_at_utc": r["retrieved_at_utc"], "file": r["file"],
               "sha256": sha256(cache / r["file"])} for r in files["requests"] if "error" not in r]
    for document in ("Final%20Starting%20Grid", "Final%20Race%20Classification"):
        source.append({"url": "https://www.fia.com/sites/default/files/decision-document/"
                       f"2024%20{event}%20Grand%20Prix%20-%20{document}.pdf", "file": None})
    return data, identities, dict(race_id=race_id, race_session=race,
                                 qualifying_session=q, practice_session=practice), source, conflicts


def build(source, cache, output):
    races = []
    for directory in sorted((source / "data").glob("2024_*")):
        info = report(directory)
        if not (directory / "post_grid_entrants.csv").is_file():
            continue
        grid = pd.read_csv(directory / "post_grid_entrants.csv")
        q = pd.read_csv(directory / "post_qualifying_entrants.csv")
        labels = pd.read_csv(directory / "podium_labels.csv")
        data = q.merge(grid[KEYS + ["grid_position"]], on=KEYS, validate="one_to_one")
        data = data.merge(labels[KEYS + [TARGET]], on=KEYS, validate="one_to_one")
        qk = info["qualifying_session"]["session_key"]
        raw = directory / "raw"
        weather = qualifying_weather(read(raw / f"weather_session_key-{qk}.json"),
                                     read(raw / f"race_control_session_key-{qk}.json"))
        for field, value in weather.items():
            data[field] = value
        if info["race_id"] == "2024_monaco_gp":
            # FIA documents 37 and 38 disqualify both Haas cars from qualifying.
            data.loc[data.driver_number.isin([20, 27]), ["qualifying_position", "qualifying_gap_seconds"]] = None
        files = sorted(p for p in directory.rglob("*") if p.is_file())
        sources = [{"file": p.relative_to(source).as_posix(), "sha256": sha256(p)} for p in files]
        jolpica, = (directory / "raw" / "jolpica").glob("*_results.json.json")
        j_race, = read(jolpica)["MRData"]["RaceTable"]["Races"]
        identities = {int(x["number"]): x["Driver"]["driverId"] for x in j_race["Results"]}
        if info["race_id"] == "2024_monaco_gp":
            for number in (20, 27):
                sources.append({"url": "https://www.fia.com/sites/default/files/decision-document/"
                                f"2024%20Monaco%20Grand%20Prix%20-%20Infringement%20-%20Car%20{number}%20-%20Technical%20non-compliance.pdf",
                                "file": None})
        rid = info["race_id"]
        pit = HISTORICAL_PIT_LANE.get(rid, ())
        conflicts = [f"Car {number}: FIA final grid pit-lane start" for number in pit]
        if pit:
            data.loc[data.driver_number.isin(pit), "grid_position"] = None
            event = EVENTS[rid[5:-3]]
            sources.append({"url": "https://www.fia.com/sites/default/files/decision-document/"
                            f"2024%20{event}%20Grand%20Prix%20-%20Final%20Starting%20Grid.pdf", "file": None})
        races.append((data, identities, info, sources, conflicts))
    for number, country in ((11, "austria"), (12, "great_britain"), (14, "belgium"), (18, "singapore")):
        races.append(new_race(cache / str(number), country))
    races.sort(key=lambda item: pd.Timestamp(item[2]["race_session"]["date_start"]))
    race_ids = [item[2]["race_id"] for item in races]
    if len(set(race_ids)) != len(races) or len({item[2]["race_session"]["session_key"] for item in races}) != len(races):
        raise ValueError("Duplicate historical weekend")

    for stage in m3.STAGES:
        destination = output / stage
        destination.mkdir(parents=True, exist_ok=True)
        columns = IDENTITY + m3.features(stage)
        features, targets, crosswalk, lineage, race_meta, source_index = [], [], [], [], [], []
        for data, identities, info, sources, conflicts in races:
            rid = info["race_id"]
            eligible = []
            features.append(data[columns])
            targets.append(data[KEYS + [TARGET]])
            source_index.append(dict(race_id=rid, sources=sources, conflicts=conflicts,
                                     fia_document_index=FIA + EVENTS[rid[5:-3]] + "%20Grand%20Prix"))
            for row in data.to_dict("records"):
                n = row["driver_number"]
                person = identities.get(n)
                canonical = f"jolpica:{person}" if person else None
                if canonical:
                    eligible.append(canonical)
                crosswalk.append(dict(race_id=rid, driver_number=n, driver_id=canonical,
                                      review_status="unresolved"))
                for field in columns + [TARGET]:
                    lineage.append(dict(task="podium", row_key=json.dumps(dict(race_id=rid, driver_number=n)),
                                        field_name=field, selected_source="derived", source_record_refs="[]",
                                        derived_from=json.dumps([f"sources.json#{rid}"]), review_status="unresolved",
                                        resolution_notes="Candidate transformation. Row-level anchors and availability pending."))
            race_meta.append(dict(race_id=rid, race_start_utc=info["race_session"]["date_start"],
                                  source_session_keys={key: info[f"{key}_session"]["session_key"]
                                                       for key in ("qualifying", "race", "practice")},
                                  eligible_driver_ids=eligible, prediction_cutoffs_utc={}))
        features = pd.concat(features, ignore_index=True)
        labels = pd.concat(targets, ignore_index=True)
        if features.duplicated(KEYS).any() or not labels[TARGET].isin((0, 1)).all() or not labels.groupby("race_id")[TARGET].sum().eq(3).all():
            raise ValueError("Invalid expansion keys or labels")
        # Hash the source index first so every lineage row can anchor its race's
        # external evidence bundle. Promotion requires raw record-level lineage.
        source_table = {"races": source_index}
        source_path = destination / "sources.json"
        json_file(source_path, source_table)
        source_digest = sha256(source_path)
        for record in lineage:
            record["source_record_refs"] = json.dumps([dict(
                source="derived", relative_path="sources.json",
                record_key=json.loads(record["row_key"])["race_id"], sha256=source_digest)])
        payload = {
            "features.csv": ("features", features),
            "labels.csv": ("labels", labels),
            "crosswalk.csv": ("crosswalk", pd.DataFrame(crosswalk)),
            "lineage.csv": ("lineage", pd.DataFrame(lineage, columns=LINEAGE)),
            "sources.json": ("metadata", source_table),
            "quality.json": ("metadata", {"unresolved_issues": [
                "Reviewed publication cutoffs and per-field availability missing",
                "Independent roster, identity, pace and final label attestations pending",
                *([] if stage != "post_grid" else [
                    "Six final grids contain FIA-documented pit-lane starters; numeric slots are inapplicable"
                ])],
                "missing_values": features.isna().sum().to_dict(),
                "full_numeric_grid_candidates": [
                    row[2]["race_id"] for row in races
                    if row[0].grid_position.notna().all() and row[0].grid_position.is_unique
                ]}),
        }
        manifest = []
        for name, (role, table) in payload.items():
            path = destination / name
            if isinstance(table, pd.DataFrame):
                csv_file(path, table)
            else:
                json_file(path, table)
                table = pd.DataFrame([table])
            manifest.append(dict(role=role, relative_path=name, sha256=sha256(path),
                                 row_count=len(table), ordered_columns=list(table)))
        json_file(destination / "handoff.json", dict(
            handoff_id=f"M2-PODIUM-2024-DRAFT-{stage}", contract_version="2.0", task="podium",
            stage_or_mode=stage, files=manifest, races=race_meta, lineage_path="lineage.csv",
            crosswalk_paths=["crosswalk.csv"], quality_report_path="quality.json", assumption_decisions={},
            review_status="unresolved", reviewer="", reviewed_at_utc=None, approved_for_modeling=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for argument in ("source", "cache", "output"):
        parser.add_argument(f"--{argument}", type=Path, required=True)
    args = parser.parse_args()
    if args.output.resolve().is_relative_to(args.source.resolve()) or args.output.resolve().is_relative_to(args.cache.resolve()):
        parser.error("Output must be separate from the read-only inputs")
    build(args.source, args.cache, args.output)
