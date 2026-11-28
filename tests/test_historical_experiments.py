"""Acceptance tests using fitted models and the checked-in historical snapshot."""
from pathlib import Path
import shutil

import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest

from f1_dashboard import historical_page
from modelling.historical_data import LAP_FEATURES, RF_FEATURES
from modelling.historical_experiments import load_artifact, train, verify


ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def packages(tmp_path_factory):
    output = tmp_path_factory.mktemp("academic_models")
    train(output)
    return output


def test_real_rebuild_and_input_boundaries(packages):
    verify(packages)
    for stage, features in RF_FEATURES.items():
        _, meta = load_artifact(packages, stage)
        inputs = pd.read_csv(packages / stage / "inputs.csv")
        assert list(inputs.columns[-len(features):]) == features
        assert "podium" not in inputs
        assert ("grid_position" in inputs) == (stage == "post_grid")
        groups = list(meta["groups"].values())
        assert len(set(sum(groups, []))) == sum(map(len, groups)) == 46
        dates = inputs.groupby("race_id").race_start_utc.first()
        assert max(dates[groups[0]]) < min(dates[groups[1]]) < min(dates[groups[2]])
        for _, entrants in inputs.groupby("race_id"):
            historical_page.podium_inputs(entrants, stage)
    pit_lap = inputs.loc[inputs.pit_lane.eq(1), "race_id"].iloc[0]
    entrants = inputs.loc[inputs.race_id.eq(pit_lap)].copy()
    entrants.loc[entrants.pit_lane.eq(1), "grid_position"] = 22
    with pytest.raises(ValueError, match="pit-lane starters"):
        historical_page.podium_inputs(entrants, "post_grid")

    _, meta = load_artifact(packages, "lap")
    assert meta["features"] == LAP_FEATURES
    tested = pd.read_csv(packages / "lap" / "test_predictions.csv")
    assert set(tested.race_id) == set(meta["groups"]["test"])
    assert tested.weather_age_s.between(0, 300).all()
    assert not tested.slow_for_review.any()
    assert set(tested.compound) <= {"SOFT", "MEDIUM", "HARD"}
    assert tested.prediction_s.notna().sum() > 500
    assert (pd.to_datetime(tested.weather_utc, format="mixed")
            <= pd.to_datetime(tested.lap_start_utc, format="mixed")).all()
    with pytest.raises(ValueError, match="covered"):
        historical_page.lap_input(meta["training_support"], "Unknown venue", "SOFT", 2, 35)


def stage_page(route, path, monkeypatch):
    monkeypatch.setattr(historical_page, "OUTPUT", path)
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()
    return app.radio(key="page").set_value(route).run()


def test_both_podium_stages_in_the_dashboard(packages, monkeypatch):
    app = stage_page("Experimental podium stages", packages, monkeypatch)
    for stage in ("Post-qualifying", "Post-grid"):
        app.selectbox(key="historical_stage").select(stage).run()
        next(item for item in app.button if item.label == "Predict experimental podium").click().run()
        assert not app.exception and not app.error
        assert any("Three unordered picks" in item.value for item in app.caption)
        assert any("Matches against archived actual podium" in item.value for item in app.markdown)


def test_practice_lap_dashboard_and_input_change(packages, monkeypatch):
    app = stage_page("Experimental lap regression", packages, monkeypatch)
    submit = lambda: next(item for item in app.button if item.label == "Predict experimental lap time")
    submit().click().run()
    assert not app.exception and not app.error
    previous = app.metric[0].value
    app.selectbox(key="historical_circuit").select("Monza").run()
    age = app.number_input(key="age_Monza")
    age.set_value(age.max)
    submit().click().run()
    assert not app.exception and not app.error
    assert app.metric[0].value.endswith(" s") and app.metric[0].value != previous
    assert any("90% of observed errors" in item.value for item in app.caption)


def test_tampered_package_fails_closed(packages, tmp_path, monkeypatch):
    root = tmp_path / "lap"
    shutil.copytree(packages / "lap", root)
    with (root / "model.joblib").open("ab") as model:
        model.write(b"changed")
    app = stage_page("Experimental lap regression", tmp_path, monkeypatch)
    assert not app.exception and not app.metric
    assert any("hash mismatch" in item.value for item in app.error)
