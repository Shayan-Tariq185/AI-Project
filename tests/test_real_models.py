from f1_dashboard import real_models


def test_stage_specific_status_is_unavailable_without_artifacts(tmp_path, monkeypatch):
    monkeypatch.setattr(real_models.m3, "ARTIFACTS", tmp_path / "podium")
    monkeypatch.setattr(real_models.lap_model, "ARTIFACTS", tmp_path / "lap")
    assert real_models.podium_status("post_qualifying") == {
        "available": False, "stage": "post_qualifying", "reason": "approved_artifact_missing"}
    assert real_models.podium_status("post_grid")["reason"] == "approved_artifact_missing"
    assert real_models.lap_status()["reason"] == "approved_artifact_missing"


def test_real_model_bridge_rejects_unknown_stage():
    try:
        real_models.podium_status("demo")
    except ValueError as error:
        assert "Unsupported podium stage" in str(error)
    else:
        raise AssertionError("Unknown stage must fail closed")


def test_status_does_not_report_unreadable_artifacts_as_available(tmp_path, monkeypatch):
    podium = tmp_path / "podium"
    lap = tmp_path / "lap"
    podium.mkdir()
    lap.mkdir()
    (podium / "post_qualifying.joblib").write_bytes(b"not a model")
    (podium / "post_qualifying.json").write_text("{}")
    (lap / "linear_regression.joblib").write_bytes(b"not a model")
    (lap / "linear_regression.json").write_text("{}")
    monkeypatch.setattr(real_models.m3, "ARTIFACTS", podium)
    monkeypatch.setattr(real_models.lap_model, "ARTIFACTS", lap)
    assert real_models.podium_status("post_qualifying")["reason"] == "artifact_incompatible"
    assert real_models.lap_status()["reason"] == "artifact_incompatible"
