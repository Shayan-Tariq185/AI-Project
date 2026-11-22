import pandas as pd

from build_m2_deliverables import ROOT
from build_lap_table import build_lap_table
from verify_m2 import verify
from build_lap_table import build_flag_windows, lap_overlaps_windows
def test_m2_pilot_deliverables():
    training = pd.read_csv(ROOT / 'data' / 'training_table.csv')
    assert training['race_id'].nunique() == 8
    assert len(training) == 159
    assert training.duplicated(['race_id', 'driver_number']).sum() == 0
    assert training.groupby('race_id')['top3_finish'].sum().eq(3).all()


def test_m2_sample_and_schedule():
    sample = pd.read_csv(ROOT / 'data' / 'sample_race.csv')
    schedule = pd.read_csv(ROOT / 'data' / 'schedule.csv')
    assert len(sample) == 20
    assert len(schedule) == 10


def test_m2_lap_quarantine():
    lap = pd.read_csv(ROOT / 'data' / 'lap' / 'lap_table.csv')
    labels = pd.read_csv(ROOT / 'data' / 'lap' / 'lap_labels.csv')
    assert len(lap) == 1857
    assert set(lap['example_id']) == set(labels['example_id'])


def test_m2_pilot_feature_invariants():
    training = pd.read_csv(ROOT / 'data' / 'training_table.csv')
    assert (training['quali_gap_s'].dropna() >= 0).all()
    assert (training.groupby('race_id')['top3_finish'].sum() == 3).all()


def test_m2_verifier_accepts_generated_exports():
    report = verify(ROOT)
    assert report['approved']


def test_m2_podiums_and_expanded_register():
    podium_files = sorted((ROOT / 'data' / 'results').glob('*_podium.csv'))
    assert len(podium_files) == 8
    expanded = pd.read_csv(ROOT / 'verification' / 'issues_expanded.csv')
    assert len(expanded) == 84


def test_m2_lap_builder_quarantines_missing_stints(tmp_path):
    data = tmp_path / 'data' / '2024_demo'
    raw = data / 'raw'
    raw.mkdir(parents=True)
    sessions = [{
        'session_key': 1,
        'meeting_key': 10,
        'session_name': 'Practice 1',
        'session_type': 'Practice',
        'circuit_key': 99,
        'date_start': '2024-01-01T10:00:00+00:00',
        'date_end': '2024-01-01T11:00:00+00:00',
    }]
    (raw / 'sessions_demo.json').write_text(pd.DataFrame(sessions).to_json(orient='records'))
    (raw / 'laps_session_key-1.json').write_text('[{"lap_number":2,"driver_number":1,"lap_duration":90,"is_pit_out_lap":false,"duration_sector_1":30,"duration_sector_2":30,"duration_sector_3":30,"date_start":"2024-01-01T10:10:00+00:00"}]')
    (raw / 'weather_session_key-1.json').write_text('[{"date":"2024-01-01T10:09:00+00:00","track_temperature":30}]')
    (raw / 'drivers_session_key-1.json').write_text('[{"driver_number":1,"full_name":"Demo Driver"}]')
    (data / 'quality_report.json').write_text('{"race_id":"2024_demo_gp","practice_session":{"session_key":1},"race_session":{"session_key":2,"meeting_key":10,"date_start":"2024-01-01T12:00:00+00:00"}}')

    features, labels, coverage = build_lap_table(tmp_path)
    assert features.empty
    assert labels.empty
    assert coverage.iloc[0]['no_stint_match'] == 1


def test_lap_flag_window_overlaps():
    control = [
        {"date": "2024-01-01T10:00:00+00:00", "flag": "YELLOW", "sector": 13},
        {"date": "2024-01-01T10:00:05+00:00", "flag": "CLEAR", "sector": 13},
    ]
    windows = build_flag_windows(control)
    lap_start = pd.Timestamp("2024-01-01T10:00:02+00:00")
    assert lap_overlaps_windows(lap_start, 5, windows)
