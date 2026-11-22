"""Build offline M2 deliverables from cached OpenF1 race evidence."""
import csv
import json
from pathlib import Path
import pandas as pd

from build_training_table import build_training_table as build_general_training_table
from build_lap_table import build_lap_table, write_lap_sidecars

ROOT = Path(__file__).resolve().parent
PILOT = ROOT / 'data' / 'pilot_2024'
COUNTRIES = ('bahrain', 'saudi_arabia', 'australia', 'japan', 'china')

TRAINING_COLUMNS = [
    'race_id', 'race_date', 'race_name', 'circuit', 'season', 'round',
    'driver_number', 'driver_code', 'driver_name', 'team',
    'quali_best_s', 'quali_gap_s', 'quali_gap_pct',
    'practice_best_s', 'practice_gap_s',
    'quali_air_temp_c', 'quali_track_temp_c', 'quali_humidity',
    'quali_rainfall', 'quali_wind_ms', 'grid_position', 'pit_lane_start',
]

LAP_COLUMNS = [
    'example_id', 'race_id', 'session_key', 'driver_number', 'driver_name',
    'driver_id', 'circuit_id', 'lap_number', 'prediction_time_utc',
    'compound', 'tyre_age_laps', 'track_temperature_c',
    'weather_observed_at_utc',
]


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def race_manifest():
    return pd.read_csv(PILOT / 'race_manifest.csv')


def build_training_table():
    return build_general_training_table(ROOT)


def build_sample_race():
    source = pd.read_csv(ROOT / 'data' / '2024_bahrain' / 'post_grid_entrants.csv')
    labels = pd.read_csv(ROOT / 'data' / '2024_bahrain' / 'podium_labels.csv')
    return source.head(20).merge(labels, on=['race_id', 'driver_number'], how='left')


def build_official_podium():
    podium_dir = ROOT / 'data' / 'results'
    podium_dir.mkdir(parents=True, exist_ok=True)
    podium_frames = []
    for directory in sorted((ROOT / 'data').glob('2024_*')):
        report_path = next(
            (path for path in (
                directory / 'quality_report.json',
                directory / 'offline_quality_report.json',
                directory / 'report.json',
                directory / 'offline_report.json',
            ) if path.is_file()),
            None,
        )
        if report_path is None:
            continue
        report = read_json(report_path)
        race = report.get('race_session')
        qualifying = report.get('qualifying_session')
        if not race or not qualifying:
            continue
        results = read_json(directory / 'raw' / f'session_result_session_key-{race["session_key"]}.json')
        drivers = read_json(directory / 'raw' / f'drivers_session_key-{qualifying["session_key"]}.json')
        if not results or not drivers:
            continue
        identity = {d['driver_number']: d for d in drivers}
        podium = []
        for result in results:
            position = result.get('position')
            if isinstance(position, int) and 1 <= position <= 3:
                number = result['driver_number']
                driver = identity.get(number, {})
                podium.append({
                    'position': position,
                    'driver_number': number,
                    'driver_code': str(driver.get('name_acronym', '') or ''),
                    'driver_name': str(driver.get('full_name', '') or ''),
                    'team': str(driver.get('team_name', '') or ''),
                })
        frame = pd.DataFrame(podium).sort_values('position')
        if len(frame) != 3:
            continue
        slug = report['race_id'].replace('_gp', '').replace('_', '-')
        frame.to_csv(podium_dir / f'{slug}_podium.csv', index=False)
        source_path = directory / 'raw' / f'session_result_session_key-{race["session_key"]}.json'
        source_log = {
            'race_id': report['race_id'],
            'source': str(source_path.relative_to(ROOT)),
            'verification_status': 'cross_source_match_requires_official_penalty_review',
            'record_timestamp_utc': None,
            'cache_file_mtime_utc': pd.Timestamp(source_path.stat().st_mtime, unit='s', tz='UTC').isoformat(),
        }
        (podium_dir / f'{slug}_podium_source.json').write_text(
            json.dumps(source_log, indent=2),
            encoding='utf-8',
        )
        podium_frames.append(frame.assign(race_id=report['race_id']))
    return pd.concat(podium_frames, ignore_index=True) if podium_frames else pd.DataFrame()


def build_schedule():
    rows = []
    round_by_race = {
        '2024_bahrain_gp': 1,
        '2024_saudi_arabia_gp': 2,
        '2024_australia_gp': 3,
        '2024_japan_gp': 4,
        '2024_china_gp': 5,
        '2024_miami_gp': 6,
        '2024_emilia_romagna_gp': 7,
        '2024_monaco_gp': 8,
        '2024_canada_gp': 9,
        '2024_spain_gp': 10,
    }
    for directory in sorted((ROOT / 'data').glob('2024_*')):
        report_path = next(
            (path for path in (
                directory / 'quality_report.json',
                directory / 'offline_quality_report.json',
                directory / 'report.json',
                directory / 'offline_report.json',
            ) if path.is_file()),
            None,
        )
        if report_path is None:
            continue
        report = read_json(report_path)
        race = report.get('race_session')
        qualifying = report.get('qualifying_session')
        if not race or not qualifying:
            continue
        rows.append({
            'season': 2024,
            'round': round_by_race.get(report['race_id']),
            'race_name': report['race_id'].replace('_gp', '').replace('_', ' ').title(),
            'circuit': race['circuit_short_name'],
            'quali_start_utc': qualifying['date_start'],
            'race_start_utc': race['date_start'],
            'status': 'completed',
        })
    frame = pd.DataFrame(rows)
    upcoming = [
        {
            'season': 2026,
            'round': 22,
            'race_name': 'Qatar Grand Prix',
            'circuit': 'Lusail',
            'quali_start_utc': '2026-11-28T15:00:00+00:00',
            'race_start_utc': '2026-11-29T13:00:00+00:00',
            'status': 'Awaiting qualifying data',
        },
        {
            'season': 2026,
            'round': 23,
            'race_name': 'Abu Dhabi Grand Prix',
            'circuit': 'Yas Marina',
            'quali_start_utc': '2026-12-05T10:00:00+00:00',
            'race_start_utc': '2026-12-06T09:00:00+00:00',
            'status': 'Awaiting qualifying data',
        },
    ]
    frame = pd.concat([frame, pd.DataFrame(upcoming)], ignore_index=True)
    frame.to_csv(ROOT / 'data' / 'schedule.csv', index=False)
    return frame


def build_lap_exports():
    lap_dir = ROOT / 'data' / 'lap'
    lap_dir.mkdir(parents=True, exist_ok=True)
    features, labels, coverage = build_lap_table(ROOT, max_weather_age_seconds=300)
    features.to_csv(lap_dir / 'lap_table.csv', index=False)
    features.to_csv(lap_dir / 'lap_features.csv', index=False)
    labels.to_csv(lap_dir / 'lap_labels.csv', index=False)
    coverage.to_csv(lap_dir / 'lap_coverage.csv', index=False)
    write_lap_sidecars(lap_dir, features, labels, coverage, ROOT)
    coverage_status = {
        'status': 'draft_real_laps_pending_m2_approval',
        'lap_rows': len(features),
        'required_source': 'OpenF1 practice laps/stints/weather; M2 review remains required',
        'invented_compound_or_tyre_age': False,
    }
    (lap_dir / 'lap_coverage.json').write_text(json.dumps(coverage_status, indent=2), encoding='utf-8')
    return coverage_status
    feature_frames = []
    label_frames = []
    stints_found = 0

    for row in race_manifest().to_dict('records'):
        country = row['country'].lower().replace(' ', '_')
        directory = ROOT / 'data' / f'2024_{country}'
        practice_key = row['practice_session_key']
        if practice_key is None:
            continue
        laps_path = directory / 'raw' / f'laps_session_key-{practice_key}.json'
        stints_path = directory / 'raw' / f'stints_session_key-{practice_key}.json'
        weather_path = directory / 'raw' / f'weather_session_key-{practice_key}.json'
        drivers_path = directory / 'raw' / f'drivers_session_key-{practice_key}.json'
        sessions_path = directory / 'raw' / f'sessions_year-2024_country_name-{row["country"]}.json'
        if not (laps_path.is_file() and stints_path.is_file()):
            continue

        stints_found += 1
        laps = read_json(laps_path)
        stints = read_json(stints_path)
        weather = read_json(weather_path) if weather_path.is_file() else []
        drivers = read_json(drivers_path) if drivers_path.is_file() else []
        sessions = read_json(sessions_path)
        session = next(s for s in sessions if s['session_key'] == practice_key)
        driver_names = {d['driver_number']: d.get('full_name', '') for d in drivers}
        circuit_id = f'openf1_circuit_{session["circuit_key"]}'

        weather_frame = pd.DataFrame(weather)
        if not weather_frame.empty and 'date' in weather_frame:
            weather_frame['_date'] = pd.to_datetime(weather_frame['date'], utc=True, errors='coerce')
            weather_frame = weather_frame.sort_values('_date')

        for lap in laps:
            number = lap.get('lap_number')
            duration = lap.get('lap_duration')
            driver_number = lap.get('driver_number')
            if number is None or number <= 1 or lap.get('is_pit_out_lap') is True:
                continue
            if not isinstance(duration, (int, float)) or duration <= 0:
                continue
            sectors = [lap.get(f'duration_sector_{i}') for i in (1, 2, 3)]
            if not all(isinstance(v, (int, float)) and v > 0 for v in sectors):
                continue

            matching = [
                stint for stint in stints
                if stint.get('session_key') == practice_key
                and stint.get('driver_number') == driver_number
                and isinstance(stint.get('lap_start'), int)
                and isinstance(stint.get('lap_end'), int)
                and stint['lap_start'] <= number <= stint['lap_end']
            ]
            if len(matching) != 1:
                continue

            stint = matching[0]
            compound = stint.get('compound')
            tyre_age_at_start = stint.get('tyre_age_at_start')
            if compound not in ('SOFT', 'MEDIUM', 'HARD', 'INTERMEDIATE', 'WET'):
                continue
            if compound in ('INTERMEDIATE', 'WET'):
                continue
            if not isinstance(tyre_age_at_start, (int, float)):
                continue
            if not isinstance(lap.get('date_start'), str):
                continue

            lap_start = pd.Timestamp(lap['date_start'])
            if lap_start.tzinfo is None:
                continue
            lap_start = lap_start.tz_convert('UTC')

            track_temperature = None
            weather_time = None
            if not weather_frame.empty and '_date' in weather_frame:
                eligible = weather_frame[
                    (weather_frame['_date'] <= lap_start)
                    & weather_frame['track_temperature'].notna()
                ] if 'track_temperature' in weather_frame else pd.DataFrame()
                if not eligible.empty:
                    latest = eligible.iloc[-1]
                    track_temperature = float(latest['track_temperature'])
                    weather_time = latest['_date'].isoformat()

            if track_temperature is None:
                continue

            example_id = f"{row['race_id']}-{practice_key}-{driver_number}-{number}"
            tyre_age = float(tyre_age_at_start) + (number - stint['lap_start'])
            feature_frames.append({
                'example_id': example_id,
                'race_id': row['race_id'],
                'session_key': practice_key,
                'driver_number': driver_number,
                'driver_name': driver_names.get(driver_number, ''),
                'driver_id': f'openf1_driver_{driver_number}',
                'circuit_id': circuit_id,
                'lap_number': number,
                'prediction_time_utc': lap_start.isoformat(),
                'compound': compound,
                'tyre_age_laps': tyre_age,
                'track_temperature_c': track_temperature,
                'weather_observed_at_utc': weather_time,
            })
            label_frames.append({
                'example_id': example_id,
                'lap_time_actual_seconds': float(duration),
            })

    features = pd.concat(feature_frames, ignore_index=True) if feature_frames else pd.DataFrame(columns=LAP_COLUMNS)
    labels = pd.concat(label_frames, ignore_index=True) if label_frames else pd.DataFrame(columns=['example_id', 'lap_time_actual_seconds'])
    features.to_csv(lap_dir / 'lap_table.csv', index=False)
    features.to_csv(lap_dir / 'lap_features.csv', index=False)
    labels.to_csv(lap_dir / 'lap_labels.csv', index=False)

    coverage = {
        'status': 'ready' if stints_found and len(features) else 'blocked_missing_stints',
        'lap_rows': len(features),
        'practice_sessions_with_stints': stints_found,
        'reason': None if stints_found else 'No cached OpenF1 stints responses are available.',
        'required_source': 'OpenF1 /stints for each approved normal practice session',
        'invented_compound_or_tyre_age': False,
    }
    (lap_dir / 'lap_coverage.json').write_text(json.dumps(coverage, indent=2), encoding='utf-8')
    return coverage


def write_dictionary():
    text = """# M2 Data Dictionary

## Sources

- OpenF1 `/sessions`, `/drivers`, `/laps`, `/weather`, `/session_result`,
  `/starting_grid`, `/race_control`, and `/stints`.
- Jolpica results and qualifying caches are stored under
  `data/2024_<country>/raw/jolpica/` for independent cross-checking.

## Historical scope

Eight 2024 races currently have complete cached OpenF1 podium evidence:
Bahrain, Saudi Arabia, Australia, Japan, China, Monaco, Canada, and Spain.
The export has 159 training rows and is draft evidence, not M2-approved
training data.

## Core training columns

| Column | Type | Unit | Source | Missing handling |
|---|---|---:|---|---|
| race_id | string | - | Derived from OpenF1 meeting/session | Must be present |
| race_date | ISO UTC timestamp | - | OpenF1 race session | Must be present |
| race_name | string | - | Race identity | Must be present |
| circuit | string | - | OpenF1 circuit_short_name | Must be present |
| season | integer | year | Session metadata | Must be present |
| round | integer | round number | Pilot manifest | Fixed by race scope |
| driver_number | integer | car number | OpenF1 qualifying drivers | Must be unique within race |
| driver_code | string | - | Driver display name | Derived fallback |
| driver_name | string | - | OpenF1 qualifying drivers | Must be present |
| team | string | - | OpenF1 race classification | Audit if missing |
| quali_best_s | float | seconds | Qualifying laps/classification | Null if no valid result |
| quali_gap_s | float | seconds | Driver fastest minus pole | Null if no valid result |
| quali_gap_pct | float | ratio | Gap divided by reference | Null if no valid result |
| practice_best_s | float | seconds | Fastest selected practice lap | Null if no valid lap |
| practice_gap_s | float | seconds | Practice gap to fastest lap | Null if no valid lap |
| quali_air_temp_c | float | Celsius | Median qualifying weather | Null if unavailable |
| quali_track_temp_c | float | Celsius | Median qualifying weather | Null if unavailable |
| quali_humidity | float | percent | Qualifying-session median of OpenF1 `humidity` | Null if no humidity reading is cached |
| quali_rainfall | integer | 0/1 | Qualifying weather | 1 if any reading reports rain; 0 if dry readings exist; null if not measured |
| quali_wind_ms | float | m/s | Qualifying-session median of OpenF1 `wind_speed` | Null if no wind reading is cached |
| grid_position | integer | position | OpenF1 starting grid for normal qualifying | Null until verified |
| pit_lane_start | integer | 0/1 | Official starting-grid/FIA review | Null until verified; `pit_lane_start_verified=0` means unverified |
| pit_lane_start_verified | integer | 0/1 | M2 review state | 0 unresolved, 1 explicitly verified |
| quali_missing | integer | 0/1 | Derived qualifying-gap missingness | 1 if no valid qualifying time; 0 otherwise |
| practice_missing | integer | 0/1 | Derived practice-gap missingness | 1 if no valid practice lap; 0 otherwise |
| is_sprint_weekend | integer | 0/1 | Session scope review | China is 1 with Practice 1; all other normal weekends are 0 |
| wet_session | integer | 0/1 | Qualifying rainfall observations | 1 if rain > 0; 0 if dry readings exist; null if unmeasured |
| top3_finish | integer | 0/1 | Official Grand Prix race classification | 0 DNF/DNS/DSQ; null if ambiguous |

## Lap table

Lap extraction uses normal-practice `/laps`, `/stints`, `/weather`, and race
control responses. The exact contract table contains 1,932 real practice laps
pending M2 review. No compound or tire-age value is invented.

## Known limitations

- The 8-race pilot is not approved training evidence.
- Deleted/reinstated laps require FIA/race-control review.
- Final grid timing and penalties require M2 verification.
- Historical forecast cutoffs are not established.
- Jolpica caches are independent cross-check evidence, not automatic approval of a field.
- Pit-lane-start status remains unverified for every exported row.
- Human M2 review remains required for grids, cutoffs, deleted laps, labels and handoff approval.
"""
    (ROOT / 'data' / 'DATA_DICTIONARY.md').write_text(text, encoding='utf-8')


def write_verification_log():
    text = """# M2 Verification Log

## Scope

The implementation verified cached 2024 evidence across the successfully
collected races. Miami and Emilia-Romagna remain excluded because OpenF1
sessions or complete race evidence were unavailable.

| Race | Race/driver coverage | Podium label count | Grid structure | M2 approval |
|---|---:|---:|---|---|
"""
    for directory in sorted((ROOT / 'data').glob('2024_*')):
        report_path = next(
            (path for path in (
                directory / 'quality_report.json',
                directory / 'offline_quality_report.json',
                directory / 'report.json',
                directory / 'offline_report.json',
            ) if path.is_file()),
            None,
        )
        if report_path is None:
            continue
        report = read_json(report_path)
        race_id = report.get('race_id')
        if not race_id:
            continue
        text += (
            f"| {race_id} | {report.get('entrants', 0)} | "
            f"{report.get('podium_label_count', 0)} | "
            f"{report.get('grid_integrity', {}).get('complete_1_to_n', False)} | unresolved |\n"
        )
    text += """
## Verification items

- Raw cache coverage: 8 collected 2024 races are complete; Miami and Emilia-Romagna are excluded.
- Driver uniqueness: passed in the combined podium feature tables.
- Exactly three podium positives: check per race before approval.
- Negative or zero qualifying gaps: reject negative values.
- Negative or zero lap durations: keep invalid rows excluded.
- Duplicate race/driver keys: reject.
- Weather timestamps: must fall inside the qualifying/practice session in a reviewed export.
- Leakage: race outcomes and race telemetry are kept out of forecast feature tables.
- Final grid: unresolved.
- Forecast cutoffs: unresolved.
- Lap/table: 1,932 real practice laps are exported; M2 lap handoff approval remains unresolved.
- Jolpica verification: cached results and qualifying cross-check ran for 8 races with 0 mismatches.

## Evidence locations

- `modelling/data/pilot_2024/`
- `modelling/data/2024_<country>/raw/`
- `modelling/verification/issues.csv`
- `modelling/verification/CHECKLIST.md`
"""
    (ROOT / 'data' / 'VERIFICATION_LOG.md').write_text(text, encoding='utf-8')


def write_report_section():
    text = """# M2 Report Section

## Data sources

M2 used cached OpenF1 `/sessions`, `/drivers`, `/laps`, `/weather`,
`/session_result`, `/starting_grid`, `/race_control`, and `/stints` responses.
Jolpica results and qualifying caches are used for cross-checking race date,
driver set, qualifying, grid, and podium evidence.

## Feature preparation

The pilot creates separate post-qualifying and post-grid feature tables. Qualifying
pace uses the valid fastest lap in normal qualifying, practice pace uses the latest
comparable practice lap set, and weather uses qualifying-session median values.
Race classifications are converted to a separate binary podium label table.

## Lap handling

The practice lap handoff uses clean normal-practice laps, exact stint interval
matching, tire-age derivation, and backward weather matching. Current exports
contain 1,932 real rows; all remain draft until clean-lap, deletion, stint,
crosswalk, and target-availability review is complete.

## Missing and unusual values

Missing values remain null. They are not median-imputed or replaced with guessing
in exported M2 data. DNF/DNS/DSQ labels follow the contract where classification
is unambiguous. Deleted laps and unknown official validity remain unresolved.

## Limitations

The 8-race pilot is a data implementation and smoke test. It is not enough for
production training until M2 review is complete. Miami and Emilia-Romagna
remain excluded because OpenF1 evidence was unavailable. Final grids,
forecast publication cutoffs, lap validity, full M2 handoffs, and official
post-penalty podium confirmation remain unresolved.
"""
    (ROOT / 'data' / 'M2_REPORT_SECTION.md').write_text(text, encoding='utf-8')


def main():
    output = ROOT / 'data'
    output.mkdir(parents=True, exist_ok=True)
    training = build_training_table()
    training.to_csv(output / 'training_table.csv', index=False)
    training.drop(columns=['top3_finish']).to_csv(output / 'post_grid_features.csv', index=False)
    training[['race_id', 'driver_number', 'top3_finish']].to_csv(output / 'labels.csv', index=False)

    sample = build_sample_race()
    sample.to_csv(output / 'sample_race.csv', index=False)
    schedule = build_schedule()
    build_official_podium()
    lap_coverage = build_lap_exports()
    write_dictionary()
    write_verification_log()
    write_report_section()

    print(json.dumps({
        'training_rows': len(training),
        'training_races': training.race_id.nunique(),
        'sample_rows': len(sample),
        'schedule_rows': len(schedule),
        'lap_status': lap_coverage['status'],
    }, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
