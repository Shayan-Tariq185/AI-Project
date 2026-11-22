"""Build a general M2 historical podium training table from reviewed per-race evidence."""
import argparse
import json
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parent

ROUND_BY_RACE = {
    "2024_bahrain_gp": 1,
    "2024_saudi_arabia_gp": 2,
    "2024_australia_gp": 3,
    "2024_japan_gp": 4,
    "2024_china_gp": 5,
    "2024_miami_gp": 6,
    "2024_emilia_romagna_gp": 7,
    "2024_monaco_gp": 8,
    "2024_canada_gp": 9,
    "2024_spain_gp": 10,
}


def fastest_lap(laps, driver_number=None):
    durations = []
    for lap in laps:
        if driver_number is not None and lap.get("driver_number") != driver_number:
            continue
        duration = lap.get("lap_duration")
        if isinstance(duration, (int, float)) and duration > 0:
            durations.append(float(duration))
    return min(durations) if durations else None


def build_training_table(root=ROOT):
    root = Path(root)
    frames = []
    for directory in sorted((root / "data").glob("2024_*")):
        post_grid = directory / "post_grid_entrants.csv"
        labels = directory / "podium_labels.csv"
        quality = next(
            (
                path for path in (
                    directory / "quality_report.json",
                    directory / "offline_quality_report.json",
                    directory / "report.json",
                    directory / "offline_report.json",
                )
                if path.is_file()
            ),
            None,
        )
        raw = directory / "raw"
        if not post_grid.is_file() or not labels.is_file():
            continue
        if quality is None:
            continue

        report = json.loads(quality.read_text(encoding="utf-8"))
        qualifying = report.get("qualifying_session")
        practice = report.get("practice_session")
        race = report.get("race_session")
        if not qualifying or not practice or not race:
            continue

        frame = pd.read_csv(post_grid).merge(
            pd.read_csv(labels),
            on=["race_id", "driver_number"],
            how="left",
        )
        if frame.duplicated(["race_id", "driver_number"]).any():
            raise ValueError(f"Duplicate race/driver rows in {directory}")

        sessions_path = next(raw.glob("sessions_*.json"), None)
        sessions = json.loads(sessions_path.read_text()) if sessions_path else []
        race_session = next(
            (session for session in sessions if session.get("session_key") == race["session_key"]),
            race,
        )

        quali_laps_path = raw / f"laps_session_key-{qualifying['session_key']}.json"
        practice_laps_path = raw / f"laps_session_key-{practice['session_key']}.json"
        weather_laps_path = raw / f"weather_session_key-{qualifying['session_key']}.json"
        quali_laps = json.loads(quali_laps_path.read_text()) if quali_laps_path.is_file() else []
        practice_laps = json.loads(practice_laps_path.read_text()) if practice_laps_path.is_file() else []
        weather = json.loads(weather_laps_path.read_text()) if weather_laps_path.is_file() else []

        def weather_median(field):
            values = [
                float(row[field]) for row in weather
                if isinstance(row.get(field), (int, float)) and pd.notna(row[field])
            ]
            return pd.Series(values).median() if values else None

        pole = fastest_lap(quali_laps)
        frame["quali_best_s"] = frame["driver_number"].map(
            lambda number: fastest_lap(quali_laps, number)
        )
        frame["quali_gap_s"] = frame["qualifying_gap_seconds"]
        frame["quali_gap_pct"] = frame["quali_gap_s"].map(
            lambda gap: gap / pole if pole and pd.notna(gap) else None
        )
        frame["practice_best_s"] = frame["driver_number"].map(
            lambda number: fastest_lap(practice_laps, number)
        )
        frame["practice_gap_s"] = frame["practice_gap_seconds"]
        frame["quali_missing"] = frame["quali_gap_s"].isna().astype(int)
        frame["practice_missing"] = frame["practice_gap_s"].isna().astype(int)
        sprint = practice["session_name"] == "Practice 1" and race.get("country_name") == "China"
        frame["is_sprint_weekend"] = int(sprint)
        wet_values = [
            row.get("rainfall") for row in weather
            if isinstance(row.get("rainfall"), (int, float))
        ]
        frame["wet_session"] = int(any(value > 0 for value in wet_values)) if wet_values else None
        frame["race_date"] = race_session.get("date_start")
        frame["race_name"] = report["race_id"].replace("_gp", "").replace("_", " ").title()
        frame["circuit"] = race_session.get("circuit_short_name")
        frame["season"] = race_session.get("year", 2024)
        frame["driver_code"] = frame["driver_name"].astype(str).str.extract(r"([A-Z]{3})", expand=False)
        frame["team"] = None

        draft_path = directory / "draft_entrants.csv"
        if draft_path.is_file():
            draft = pd.read_csv(draft_path)
            team_map = draft.set_index("driver_number")["team_name"].to_dict()
            frame["team"] = frame["driver_number"].map(team_map)

        frame["quali_humidity"] = weather_median("humidity")
        frame["quali_wind_ms"] = weather_median("wind_speed")
        frame["pit_lane_start"] = None
        frame["pit_lane_start_verified"] = 0
        frame["round"] = ROUND_BY_RACE.get(report["race_id"])
        frame.rename(columns={"is_podium_actual": "top3_finish"}, inplace=True)
        frames.append(frame)

    if not frames:
        raise ValueError("No completed M2 race directories found")

    table = pd.concat(frames, ignore_index=True)
    table["round"] = table["race_id"].map(ROUND_BY_RACE)

    columns = [
        "season", "round", "race_id", "race_date", "race_name", "circuit",
        "driver_number", "driver_code", "driver_name", "team",
        "quali_best_s", "quali_gap_s", "quali_gap_pct",
        "practice_best_s", "practice_gap_s",
        "qualifying_air_temp_c", "qualifying_track_temp_c",
        "quali_humidity", "qualifying_rainfall", "quali_wind_ms",
        "grid_position", "pit_lane_start", "pit_lane_start_verified",
        "quali_missing", "practice_missing", "is_sprint_weekend",
        "wet_session", "top3_finish",
    ]
    if "qualifying_air_temp_c" not in table:
        table["qualifying_air_temp_c"] = None
    if "qualifying_track_temp_c" not in table:
        table["qualifying_track_temp_c"] = None
    if "qualifying_rainfall" not in table:
        table["qualifying_rainfall"] = None

    table = table[columns]
    table.rename(columns={
        "qualifying_air_temp_c": "quali_air_temp_c",
        "qualifying_track_temp_c": "quali_track_temp_c",
        "qualifying_rainfall": "quali_rainfall",
    }, inplace=True)
    table.sort_values(["race_date", "driver_number"], inplace=True)
    return table


def verify_training_table(table):
    if table.duplicated(["race_id", "driver_number"]).any():
        raise ValueError("Duplicate race/driver keys")
    if table["quali_gap_s"].dropna().lt(0).any():
        raise ValueError("Negative qualifying gaps")
    totals = table.groupby("race_id")["top3_finish"].sum()
    if not totals.eq(3).all():
        raise ValueError(f"Each race must have exactly three podium labels: {totals.to_dict()}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=ROOT)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    table = build_training_table(args.root)
    verify_training_table(table)
    output = args.output or args.root / "data" / "training_table.csv"
    output.parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(output, index=False)
    print(json.dumps({
        "rows": len(table),
        "races": table["race_id"].nunique(),
        "output": str(output),
    }, indent=2))


if __name__ == "__main__":
    main()
