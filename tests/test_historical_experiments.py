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

# Sparse LSQR can take a slightly different floating-point path across BLAS
# kernels even with identical inputs. See modelling/HISTORICAL_EXPERIMENTS.md.
LAP_ERROR_ATOL_S = 2e-6
LAP_R2_ATOL = 2e-5
LAP_ERROR_FIELDS = {"mae", "rmse", "median_ae", "bias", "absolute_error_p90_s", "r2"}
LAP_HELD_OUT_LR = {"supported_circuit_lr", "by_circuit", "by_compound", "absolute_error_p90_s"}


def assert_rebuilt_lap_metrics(actual, frozen, path=()):
    assert type(actual) is type(frozen), path
    if isinstance(frozen, dict):
        assert actual.keys() == frozen.keys(), path
        for key, value in frozen.items():
            assert_rebuilt_lap_metrics(actual[key], value, (*path, key))
    elif isinstance(frozen, list):
        assert len(actual) == len(frozen), path
        for i, (observed, expected) in enumerate(zip(actual, frozen, strict=True)):
            assert_rebuilt_lap_metrics(observed, expected, (*path, i))
    elif (isinstance(frozen, float) and path[-1] in LAP_ERROR_FIELDS
          and (path[:2] == ("tuning", "candidates")
               or (len(path) >= 3 and path[0] == "metrics" and path[2] in LAP_HELD_OUT_LR)
               or path[-2:-1] == ("lr",))):
        atol = LAP_R2_ATOL if path[-1] == "r2" else LAP_ERROR_ATOL_S
        assert actual == pytest.approx(frozen, abs=atol, rel=0), path
    else:
        assert actual == frozen, path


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

def test_joint_support_and_frozen_metrics(packages):
    import json
    from modelling.lap_support import lap_rejection_reasons

    folder = packages / "lap"
    _, metadata = load_artifact(packages, "lap")
    support = metadata["training_support"]
    joint = json.loads((folder / "joint_support.json").read_text())
    results = json.loads((folder / "supplemental_evaluation.json").read_text())
    test = pd.read_csv(folder / "test_predictions.csv", float_precision="round_trip")
    assert len(test) == 983
    assert (results["test"]["legacy_marginal"]["accepted"], results["test"]["legacy_marginal"]["rejected"]) == (119, 864)
    accepted = []
    for row in test.itertuples():
        args = (support, row.circuit, row.compound, row.tyre_age_laps, row.track_temperature_c)
        if lap_rejection_reasons(*args, joint=joint):
            with pytest.raises(ValueError):
                historical_page.lap_input(*args, joint=joint)
        else:
            historical_page.lap_input(*args, joint=joint)
            accepted.append(row.Index)
    summary = results["test"]["joint_ui"]
    assert (summary["accepted"], summary["rejected"]) == (len(accepted), len(test) - len(accepted))
    assert len(accepted) == 36
    for model, column in {"lr": "prediction_s", "circuit_mean": "train_circuit_mean_s",
                          "global_mean": "train_global_mean_s"}.items():
        errors = test.loc[accepted, column] - test.loc[accepted, "duration_s"]
        assert summary["accepted_only"][model]["mae"] == pytest.approx(errors.abs().mean())
        assert summary["accepted_only"][model]["rmse"] == pytest.approx((errors.pow(2).mean()) ** .5)
    for stage in (*RF_FEATURES, "lap"):
        _, meta = load_artifact(packages, stage)
        frozen = json.loads((ROOT / "delivery" / "HELD_OUT_RESULTS.json").read_text())[stage]
        rebuilt = {key: meta[key] for key in frozen}
        published = json.loads((ROOT / "delivery" / "SUPPLEMENTAL_EVALUATION.json").read_text())[stage]
        supplemental = json.loads((packages / stage / "supplemental_evaluation.json").read_text())
        if stage == "lap":
            assert_rebuilt_lap_metrics(rebuilt, frozen)
            assert_rebuilt_lap_metrics(supplemental, published)
        else:
            assert rebuilt == frozen
            assert supplemental == published


def test_rebuilt_lap_metrics_accept_observed_lsqr_drift():
    assert_rebuilt_lap_metrics(
        {"metrics": {"test": {"by_circuit": {"Lusail": {"r2": -28.935956165802214}}}}},
        {"metrics": {"test": {"by_circuit": {"Lusail": {"r2": -28.935952542972696}}}}},
    )
    assert_rebuilt_lap_metrics(
        {"all_repeat_circuit": {"lr": {"bias": 0.5479135860806703}}},
        {"all_repeat_circuit": {"lr": {"bias": 0.5479130160311493}}},
    )


@pytest.mark.parametrize(("path", "changed", "frozen"), [
    (("accepted_only", "lr", "bias"), 0.000003, 0.0),
    (("metrics", "test", "by_circuit", "Lusail", "r2"), -28.935, -28.936),
    (("accepted_only", "circuit_mean", "mae"), 2.00000001, 2.0),
    (("joint_ui", "accepted"), 37, 36),
    (("joint_ui", "reasons"), {"changed_reason": 1}, {"original_reason": 1}),
    (("tuning", "quadratic_age"), False, True),
])
def test_rebuilt_lap_metrics_reject_material_or_structural_changes(path, changed, frozen):
    for key in reversed(path):
        changed, frozen = {key: changed}, {key: frozen}
    with pytest.raises(AssertionError):
        assert_rebuilt_lap_metrics(changed, frozen)


def test_joint_lap_boundary_rules():
    from modelling.lap_support import lap_rejection_reasons

    support = {"Venue": {"compounds": ["SOFT"], "age_min": 1, "age_max": 5,
                         "temp_min": 20, "temp_max": 35}}
    joint = {"Venue": {"SOFT": {"2": {"min": 25, "max": 28, "n": 2}}}}
    for temp in (25, 28):
        assert lap_rejection_reasons(support, "Venue", "SOFT", 2, temp, joint=joint) == ()
    assert lap_rejection_reasons(support, "Venue", "SOFT", 2, 28.01, joint=joint) == (
        "temperature_outside_circuit_compound_age",)
    assert lap_rejection_reasons(support, "Venue", "SOFT", 3, 26, joint=joint) == (
        "unseen_circuit_compound_age",)
    assert lap_rejection_reasons(support, "Venue", "HARD", 2.5, float("nan"), joint=joint) == (
        "unseen_compound", "age_outside_circuit", "temperature_outside_circuit")


def event_packet(stage):
    """Synthetic test-only complete field; never published as race evidence."""
    from f1_dashboard.forecast_page import packet_template

    packet = packet_template(stage, True)
    packet["race"] = dict(race_id="test-only", name="Test-only event", circuit="Example",
                          local_date="2099-12-03", start_utc="2099-12-03T12:00:00Z")
    packet["cutoff_utc"] = "2025-02-02T12:00:00Z"
    packet["entrant_numbers"] = list(range(1, 21))
    packet["weather"].update(qualifying_air_temp_c=25, qualifying_track_temp_c=30, qualifying_rainfall=0)
    for section in packet["sources"]:
        packet["sources"][section] = dict(
            url=f"https://www.fia.com/test-only/{section}",
            observed_through_utc="2025-02-02T10:00:00Z", published_utc="2025-02-02T11:00:00Z")
    packet["drivers"] = [
        dict(driver_number=n, driver_name=f"Fixture {n}", qualifying_position=n,
             qualifying_gap_seconds=n - 1, practice_gap_seconds=None)
        for n in packet["entrant_numbers"]
    ]
    if stage == "post_grid":
        for row in packet["drivers"]:
            n = row["driver_number"]
            row.update(grid_position=n if n < 20 else None, pit_lane=int(n == 20))
    return packet


def test_packet_validation_and_saved_model_result_join(packages, tmp_path):
    from copy import deepcopy
    from f1_dashboard import archive
    from f1_dashboard.academic_forecast import compare_official_result, predict_event, validate_packet
    from f1_dashboard.contracts import utc

    now = utc("2026-01-01T12:00:00Z")
    for stage in RF_FEATURES:
        packet = event_packet(stage)
        frame = validate_packet(packet, stage, prospective=True, now=now)
        assert len(frame) == 20 and list(frame.columns) == RF_FEATURES[stage]
        if stage == "post_grid":
            assert pd.isna(frame.iloc[-1].grid_position) and frame.iloc[-1].pit_lane == 1
        model, _ = load_artifact(packages, stage)
        snapshot = predict_event(packet, stage, prospective=True, now=now, directory=packages)
        assert list(snapshot["scores"][str(n)] for n in range(1, 21)) == pytest.approx(
            model.predict_proba(frame)[:, 1])
        first = archive.save_snapshot(snapshot, tmp_path)
        assert archive.save_snapshot(snapshot, tmp_path) == first
        assert snapshot in archive.load_snapshots(tmp_path)[0]
        bad = deepcopy(packet)
        bad["drivers"].pop()
        with pytest.raises(ValueError, match="roster"):
            validate_packet(bad, stage, prospective=True, now=now)
        bad = deepcopy(packet)
        bad["sources"]["qualifying"]["published_utc"] = "2025-02-03T10:00:00Z"
        with pytest.raises(ValueError, match="published by the cutoff"):
            validate_packet(bad, stage, prospective=True, now=now)
        bad = deepcopy(packet)
        bad["cutoff_utc"] = "2025-02-02T12:00:00"
        with pytest.raises(ValueError, match="UTC"):
            validate_packet(bad, stage, prospective=True, now=now)
        bad = deepcopy(packet)
        del bad["drivers"][0]["qualifying_gap_seconds"]
        with pytest.raises(ValueError, match="Entrant requires"):
            validate_packet(bad, stage, prospective=True, now=now)
        result = dict(race_id="test-only", start_utc=packet["race"]["start_utc"],
                      published_utc="2099-12-03T15:00:00Z", source_url="https://www.fia.com/test-only/result",
                      podium=list(map(int, snapshot["picks"])))
        with pytest.raises(ValueError, match="available now"):
            compare_official_result(snapshot, result, now=now)
        assert compare_official_result(snapshot, result, now=utc("2099-12-03T16:00:00Z")) == 3
        assert archive.load_snapshots(tmp_path)[1] == []


def test_packet_forecast_apptest(packages, monkeypatch, tmp_path):
    import json
    from f1_dashboard import academic_forecast, archive

    monkeypatch.setattr(academic_forecast, "OUTPUT", packages)
    save = archive.save_snapshot
    monkeypatch.setattr(archive, "save_snapshot", lambda snapshot: save(snapshot, tmp_path))
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()
    app.selectbox(key="forecast_mode").select("Source-backed upcoming packet").run()
    assert any("Awaiting verified upcoming data" in item.value for item in app.warning)
    app.text_area(key="event_packet").set_value(json.dumps(event_packet("post_qualifying"))).run()
    assert app.button(key="run_event_rf").disabled
    app.checkbox[0].check().run()
    app.button(key="run_event_rf").click().run()
    assert not app.exception and not app.error
    app.button(key="save_event_rf").click().run()
    assert len(list(tmp_path.glob("*.json"))) == 1
    app.selectbox(key="packet_stage").select("Post-grid").run()
    assert any("stage does not match" in item.value for item in app.error)
    app.text_area(key="event_packet").set_value(json.dumps(event_packet("post_grid"))).run()
    app.checkbox[0].check().run()
    app.button(key="run_event_rf").click().run()
    assert not app.exception and not app.error
    assert app.session_state["academic_forecast"][1]["mode"] == "academic-post-grid"
    app.selectbox(key="forecast_mode").select("User-entered RF scenario").run()
    app.button(key="run_event_rf").click().run()
    assert not app.exception and not app.error
    assert app.session_state["academic_forecast"][1]["input_kind"] == "scenario"
    assert not any(item.key == "save_event_rf" for item in app.button)

    load = archive.load_snapshots
    monkeypatch.setattr(archive, "load_snapshots", lambda: load(tmp_path))
    app.radio(key="page").set_value("Forecast archive").run()
    assert not app.exception and not app.error
    assert app.subheader[0].value == "Test-only event"
    assert any("Experimental pre-race snapshot" in item.value for item in app.info)
    assert any("Experimental podium pick" in item.proto.body for item in app.get("html"))

def test_provider_sealed_prospective_and_revised_result(packages, tmp_path, monkeypatch):
    import json
    from f1_dashboard import event_records
    from f1_dashboard.contracts import utc
    from f1_dashboard.event_sources import PublicSources, canonical, digest, publish

    sources = PublicSources(tmp_path)
    packet = event_packet("post_grid")
    packet["race"]["race_id"] = "test-only"
    stamp = "2025-02-02T11:30:00Z"

    def capture(url, value, fetched=stamp):
        from f1_dashboard.event_sources import Capture

        data = canonical(value)
        sha = digest(data)
        response = Capture(url, fetched, sha, "application/json", data)
        r = response.reference
        publish(tmp_path / "sha256" / sha, data)
        publish(sources._directory(url) / (digest(canonical(r)) + ".json"), canonical(r))
        return response

    for section, evidence in packet["sources"].items():
        ref = capture(evidence["url"], {"fixture_only": section})
        evidence.update(capture=ref.reference, companions=[])
    late = packet["sources"]["roster"]["capture"].copy()
    late["fetched_utc"] = "2025-02-03T12:00:00Z"
    from copy import deepcopy
    bad = deepcopy(packet)
    bad["sources"]["roster"]["capture"] = late
    with pytest.raises(ValueError, match="unavailable by cutoff"):
        event_records.seal_prospective(bad, sources, model_dir=packages)
    with pytest.raises(ValueError, match="Offline"):
        event_records.seal_prospective(packet, PublicSources(tmp_path, offline=True), model_dir=packages)
    path, envelope = event_records.seal_prospective(packet, sources, model_dir=packages)
    assert event_records.seal_prospective(packet, sources, model_dir=packages)[0] == path
    assert event_records.read_forecast(path, sources) == envelope
    assert event_records.performance(sources)["pending"][0]["stage"] == "post_grid"
    original = path.read_bytes()
    result_store = tmp_path / "results" / "test-only"
    for edition, winner in ((2, 1), (3, 8)):
        published = f"2099-12-03T1{edition + 3}:00:00Z"
        when = "2099-12-03T18:00:00Z"
        refs = [capture(f"https://www.fia.com/test-only/edition-{edition}/{i}", {"i": i}, when).reference
                for i in range(3)]
        podium = [winner, 2, 3]
        actual = [{"driver_number": n, "position": podium.index(n) + 1 if n in podium else None,
                   "status": "CLASSIFIED" if n in podium else "DNF"} for n in range(1, 21)]
        doc = {"number": edition, "published_utc": published}
        name = digest(canonical({"document": doc, "pdf": refs[1]["sha256"], "rows": actual}))
        record = {"schema": "apex-official-result-v1", "race": packet["race"], "rows": actual,
                  "reconciled_utc": when, "document": doc, "edition": name, "sources": refs}
        event_records._save_sealed(result_store / (name + ".json"), record)
    perf = event_records.performance(sources)
    assert perf["scores"][0]["result_edition"] == name
    assert perf["aggregate"]["post_grid"]["events"] == 1
    assert len(list(result_store.glob("*.json"))) == 2 and path.read_bytes() == original
    ruined = json.loads(original)
    ruined["record"]["forecast"]["picks"][0] = "20"
    path.write_text(json.dumps(ruined))
    assert "hash mismatch" in event_records.performance(sources)["errors"][0]


def test_public_provider_view_without_live_service(monkeypatch):
    from f1_dashboard import event_page

    def status_fixture(sources, event, now):
        assert event == "qatar"
        return {"qualifying": "Awaiting published final qualifying"}

    monkeypatch.setattr(event_page, "status_for", status_fixture)
    app = AppTest.from_file(str(ROOT / "app.py"), default_timeout=30).run()
    app.selectbox(key="forecast_mode").select("Public event ingestion").run()
    next(b for b in app.button if b.label == "Check provider availability").click().run()
    assert not app.exception and not app.error
    assert any("Awaiting published final qualifying" in str(item.value) for item in app.json)
