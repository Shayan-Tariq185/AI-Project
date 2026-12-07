"""Acceptance checks for the model-first navigation and honest forecast archive."""
from pathlib import Path

from streamlit.testing.v1 import AppTest

from f1_dashboard import archive, historical_page

ROOT = Path(__file__).resolve().parents[1]


def open_app():
    return AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()


def test_default_page_runs_saved_model_not_demo_formula():
    app = open_app()
    assert not app.exception and not app.error
    assert app.radio(key="page").value == "Podium prediction"
    next(b for b in app.button if b.label == "Predict podium").click().run()
    assert not app.exception and not app.error
    cards = next(item.proto.body for item in app.get("html") if "driver-grid" in item.proto.body)
    assert cards.count('<article class="driver-card"') == 3
    assert any("uncalibrated" in c.value for c in app.caption)


def test_lap_navigation_reaches_trained_regression():
    app = open_app()
    app.radio(key="page").set_value("Lap-time prediction").run()
    next(b for b in app.button if b.label == "Predict lap time").click().run()
    assert not app.exception and not app.error
    assert app.metric[0].value.endswith(" s")
    assert any("983 laps" in c.value and "MAE" in c.value for c in app.caption)
    assert not any("awaiting M3" in m.value for m in app.markdown)


def test_missing_model_fails_clearly_without_synthetic_fallback(tmp_path, monkeypatch):
    monkeypatch.setattr(historical_page, "OUTPUT", tmp_path / "missing")
    app = open_app()
    assert not app.exception and app.error
    assert not app.metric
    assert not any('<div class="driver-grid"' in item.proto.body for item in app.get("html"))


def test_source_packet_is_available_but_missing_inputs_do_not_predict():
    app = open_app()
    app.selectbox(key="forecast_mode").select("Source-backed upcoming packet").run()
    assert not app.exception and not app.error
    assert any("Awaiting verified upcoming data" in w.value for w in app.warning)
    assert not any(b.key == "run_event_rf" for b in app.button)
    app.text_area(key="event_packet").set_value("{invalid JSON").run()
    assert not app.exception and app.error
    assert not any(b.key == "save_event_rf" for b in app.button)


def test_archive_empty_state_does_not_invent_saved_prediction(monkeypatch):
    monkeypatch.setattr(archive, "load_snapshots", lambda: ([], []))
    app = open_app()
    app.radio(key="page").set_value("Forecast archive").run()
    assert not app.exception and not app.error
    assert any("No saved forecasts yet" in i.value for i in app.info)
    assert not app.metric
    assert not any(s.key == "archive_record" for s in app.selectbox)


def test_fictional_archive_example_requires_opt_in(monkeypatch):
    monkeypatch.setattr(archive, "load_snapshots", lambda: ([], []))
    app = open_app()
    app.radio(key="page").set_value("Forecast archive").run()
    app.checkbox(key="show_archive_sample").check().run()
    assert not app.exception and not app.error
    assert app.metric[0].value == "2 / 3"
    assert "fictional" in app.subheader[0].value
    assert any("Synthetic example" in w.value for w in app.warning)
    app.checkbox(key="show_archive_sample").uncheck().run()
    assert not app.metric


def test_archive_read_errors_remain_visible(monkeypatch):
    monkeypatch.setattr(archive, "load_snapshots", lambda: ([], ["Corrupt saved forecast: test fixture"]))
    app = open_app()
    app.radio(key="page").set_value("Forecast archive").run()
    assert not app.exception
    assert any("Corrupt saved forecast" in w.value for w in app.warning)


def test_model_guide_keeps_baselines_and_scope_visible():
    app = open_app()
    app.radio(key="page").set_value("About the models").run()
    assert not app.exception and not app.error
    assert any("baseline MAE 2.44 s" in c.value for c in app.caption)
    assert any("genuine upcoming forecast" in i.value for i in app.info)
    text = " ".join(item.proto.body for item in app.get("html"))
    assert all(name in text for name in ("Shayan", "Mahrukh", "Ahmad"))
