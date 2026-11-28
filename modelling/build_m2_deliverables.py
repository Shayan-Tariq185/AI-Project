"""Build offline M2 deliverables from cached OpenF1 race evidence."""
import argparse
import json
from pathlib import Path
import pandas as pd

from build_training_table import ROUND_BY_RACE, build_training_table, verify_training_table
from build_lap_table import build_lap_table, write_lap_sidecars

ROOT = Path(__file__).resolve().parent


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def build_sample_race(root):
    source = pd.read_csv(root / 'data' / '2024_bahrain' / 'post_grid_entrants.csv')
    labels = pd.read_csv(root / 'data' / '2024_bahrain' / 'podium_labels.csv')
    return source.head(20).merge(labels, on=['race_id', 'driver_number'], how='left')


def build_official_podium(root, output):
    podium_dir = output / 'results'
    podium_dir.mkdir(parents=True, exist_ok=True)
    for directory in sorted((root / 'data').glob('2024_*')):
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
        source_path = directory / 'raw' / f'session_result_session_key-{race["session_key"]}.json'
        drivers_path = directory / 'raw' / f'drivers_session_key-{qualifying["session_key"]}.json'
        if not source_path.is_file() or not drivers_path.is_file():
            continue
        results = read_json(source_path)
        drivers = read_json(drivers_path)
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
        if sorted(row['position'] for row in podium) != [1, 2, 3]:
            continue
        frame = pd.DataFrame(podium).sort_values('position')
        slug = report['race_id'].replace('_gp', '').replace('_', '-')
        frame.to_csv(podium_dir / f'{slug}_podium.csv', index=False, lineterminator="\n")
        source_log = {
            'race_id': report['race_id'],
            'source': source_path.relative_to(root).as_posix(),
            'verification_status': 'cross_source_review_required',
            'record_timestamp_utc': None,
            'cache_file_mtime_utc': pd.Timestamp(source_path.stat().st_mtime, unit='s', tz='UTC').isoformat(),
        }
        (podium_dir / f'{slug}_podium_source.json').write_text(
            json.dumps(source_log, indent=2),
            encoding='utf-8',
        )


def build_schedule(root):
    rows = []
    for directory in sorted((root / 'data').glob('2024_*')):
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
            'round': ROUND_BY_RACE.get(report['race_id']),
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
    return frame


def build_lap_exports(root, output):
    lap_dir = output / 'lap'
    lap_dir.mkdir(parents=True, exist_ok=True)
    features, labels, coverage = build_lap_table(root, max_weather_age_seconds=300)
    if features.empty:
        raise ValueError('No lap examples. Supply the M2 practice source files.')
    features.to_csv(lap_dir / 'lap_features.csv', index=False, lineterminator="\n")
    labels.to_csv(lap_dir / 'lap_labels.csv', index=False, lineterminator="\n")
    coverage.to_csv(lap_dir / 'lap_coverage.csv', index=False, lineterminator="\n")
    write_lap_sidecars(lap_dir, features, labels, coverage, root)
    coverage_status = {
        'status': 'draft_real_laps_pending_m2_approval',
        'lap_rows': len(features),
        'required_source': 'OpenF1 practice laps/stints/weather; M2 review remains required',
        'invented_compound_or_tyre_age': False,
    }
    (lap_dir / 'lap_coverage.json').write_text(json.dumps(coverage_status, indent=2), encoding='utf-8')
    return coverage_status


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=ROOT, help="M2 modelling directory containing data/")
    parser.add_argument("--output", type=Path, required=True, help="Directory for rebuilt draft exports")
    args = parser.parse_args()
    root, output = args.root.resolve(), args.output.resolve()
    if output.is_relative_to(root):
        parser.error("Keep rebuilt exports outside the source root.")
    output.mkdir(parents=True, exist_ok=True)
    lap = build_lap_exports(root, output)
    training = build_training_table(root)
    verify_training_table(training)
    training.to_csv(output / "training_table.csv", index=False, lineterminator="\n")
    sample = build_sample_race(root)
    sample.to_csv(output / "sample_race.csv", index=False, lineterminator="\n")
    schedule = build_schedule(root)
    schedule.to_csv(output / "schedule.csv", index=False, lineterminator="\n")
    build_official_podium(root, output)
    print(json.dumps({
        "training_rows": len(training),
        "training_races": training.race_id.nunique(),
        "lap_rows": lap["lap_rows"],
        "lap_status": lap["status"],
    }, indent=2))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
