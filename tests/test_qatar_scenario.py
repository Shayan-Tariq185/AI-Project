"""AppTest coverage for the shipped, read-only Qatar analysis."""
import json
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from f1_dashboard import academic_forecast, archive, event_records, qatar_scenario
from f1_dashboard.event_sources import canonical, digest

APP = Path(__file__).resolve().parents[1] / "app.py"
MODE = "Qatar 2026 — Experimental scenario"


def open_scenario():
    app = AppTest.from_file(str(APP), default_timeout=30).run()
    app.radio(key="page").set_value("About the models").run()
    return app.checkbox(key="show_qatar_study").check().run()


def test_saved_scenario_is_read_only_and_preserves_packet_mode(monkeypatch):
    def unexpected(*args, **kwargs):
        pytest.fail("Reading the saved scenario must never run inference or archive results.")

    monkeypatch.setattr(academic_forecast, "predict_event", unexpected)
    monkeypatch.setattr(archive, "save_snapshot", unexpected)
    monkeypatch.setattr(event_records, "seal_prospective", unexpected)
    record = json.loads(qatar_scenario.SCENARIO.read_text(encoding="utf-8"))["record"]
    app = open_scenario()
    assert not app.exception and not app.error
    assert any("not a verified prospective forecast" in item.value for item in app.warning)
    assert any(record["created_utc"] in item.value for item in app.caption)
    cards = next(item.proto.body for item in app.get("html") if "driver-grid" in item.proto.body)
    assert cards.count("RF podium pick:") == 3
    for name in ("George Russell", "Kimi Antonelli", "Lando Norris"):
        assert f"RF podium pick: {name}" in cards
    rows = app.dataframe[0].value
    assert rows["Air temperature (°C)"].tolist() == [c["qualifying_air_temp_c"] for c in record["scenarios"]]
    assert rows["Top-three set vs. OpenF1"].tolist() == ["Same"] * len(record["scenarios"])
    assert not app.button

    app.radio(key="page").set_value("Podium prediction").run()
    app.selectbox(key="forecast_mode").select("Source-backed upcoming packet").run()
    assert not app.exception and not app.error
    assert app.text_area(key="event_packet").value == ""
    assert any("Awaiting verified upcoming data" in item.value for item in app.warning)


@pytest.mark.parametrize("failure", ["missing", "bad JSON", "checksum", "inconsistent scores"])
def test_missing_or_invalid_scenario_shows_error(monkeypatch, tmp_path, failure):
    target = tmp_path / "scenario.json"
    if failure == "bad JSON":
        target.write_text("{", encoding="utf-8")
    elif failure in {"checksum", "inconsistent scores"}:
        envelope = json.loads(qatar_scenario.SCENARIO.read_text(encoding="utf-8"))
        envelope["record"]["scenarios"][0]["scores"]["63"] = -1
        if failure == "inconsistent scores":
            envelope["sha256"] = digest(canonical(envelope["record"]))
        target.write_text(json.dumps(envelope), encoding="utf-8")
    monkeypatch.setattr(qatar_scenario, "SCENARIO", target)
    app = open_scenario()
    assert not app.exception
    assert any("Saved Qatar scenario" in item.value for item in app.error)
    assert not app.dataframe and not app.button
