"""AppTest coverage for the independent experimental RF workspace."""
from pathlib import Path
from unittest.mock import patch

import pandas as pd
import pytest
from sklearn.ensemble import RandomForestClassifier
from streamlit.testing.v1 import AppTest

from f1_dashboard import development_inference


ROOT = Path(__file__).resolve().parents[1]


def run_to_experimental_page():
    # Legacy replay is retained as a module, outside primary application navigation.
    return AppTest.from_string(
        "import streamlit as st\nfrom f1_dashboard import experimental_page\nexperimental_page.render(st)",
        default_timeout=30,
    ).run()


def test_custom_qualifying_order_runs_real_sklearn_callback():
    features = pd.DataFrame({"qualifying_position": [1, 2, 3, 4, 5, 6, 7, 8],
                             "unclassified": [0] * 8})
    labels = [1, 1, 1, 0, 0, 0, 0, 0]
    model = RandomForestClassifier(n_estimators=30, max_depth=3, random_state=42, n_jobs=1)
    model.fit(features, labels)
    experiment = {
        "model": model,
        "metadata": {"model_version": "SYNTHETIC TEST ONLY", "features": [
            "qualifying_position", "unclassified"], "train_races": [f"r{i}" for i in range(7)],
            "validation_races": ["r7", "r8"], "test_races": ["r9", "r10", "r11"]},
        "evaluation": {"test": {"rf_mean_hits": 1.0, "baseline_mean_hits": 1.0,
                                  "rf_average_precision": 0.5, "rf_brier": 0.1}},
    }
    with patch.object(development_inference, "load_experiment", return_value=experiment):
        app = run_to_experimental_page()
        app.radio(key="experimental_input_mode").set_value("Enter qualifying order").run()
        app.text_area(key="experimental_ranks_csv").set_value(
            "driver_number,driver_name,qualifying_position\n"
            "1,Driver One,1\n4,Driver Four,2\n16,Driver Sixteen,3\n55,Driver Fifty Five,4\n")
        app.button(key="run_experimental_custom").click().run()
    assert not app.exception, app.exception
    table = app.dataframe[-1].value
    assert len(table) == 4
    assert int(table.is_podium_pick.sum()) == 3
    assert table.podium_probability.between(0, 1).all()


def test_missing_experiment_fails_clearly_without_demo_fallback(tmp_path):
    with patch.object(development_inference, "ARTIFACT_DIR", tmp_path / "missing"):
        app = run_to_experimental_page()
    assert not app.exception, app.exception
    assert any("Experimental historical model is unavailable" in item.value for item in app.error)
    assert any("not production-verified" in item.value for item in app.warning)


@pytest.mark.skipif(not (development_inference.ARTIFACT_DIR / "metadata.json").is_file(),
                    reason="ignored saved RF artifact is created by the documented rebuild command")
def test_saved_historical_artifact_reaches_heldout_prediction_callback():
    app = run_to_experimental_page()
    race = "2024_great_britain_gp"
    app.selectbox(key="experimental_race").select(race).run()
    app.button(key="run_experimental_replay").click().run()
    assert not app.exception, app.exception
    assert any("HELD-OUT TEST" in item.value for item in app.info)
    tables = [item.value for item in app.dataframe]
    assert any(len(table) == 20 and int(table.is_podium_pick.sum()) == 3 for table in tables)
    assert app.expander, "post-prediction actual/baseline comparison must remain separate"
