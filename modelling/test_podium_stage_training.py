"""Independent podium training uses the same production gates and loader."""
import json
from pathlib import Path

import pandas as pd
import pytest

import m3


@pytest.mark.parametrize("stage,grid", [("post_qualifying", False), ("post_grid", True)])
def test_one_approved_stage_round_trips_without_touching_other_stage(
    stage, grid, reviewed_history, tmp_path, monkeypatch, capsys
):
    artifacts = tmp_path / "artifacts"
    artifacts.mkdir()
    monkeypatch.setattr(m3, "ARTIFACTS", artifacts)
    other = next(candidate for candidate in m3.STAGES if candidate != stage)
    untouched = {
        f"{other}.joblib": b"previous other-stage model",
        f"{other}.json": b"previous other-stage metadata",
        f"{other}_evaluation.json": b"previous other-stage evaluation",
        "evaluation.json": b"previous paired evaluation",
    }
    for name, body in untouched.items():
        (artifacts / name).write_bytes(body)
    history = reviewed_history.copy()
    paths = reviewed_history.attrs["m2_handoffs"]
    if not grid:
        history = history.drop(columns="grid_position")
    csv_path = tmp_path / "workflow.csv"
    history.to_csv(csv_path, index=False)
    flags = ["--grid-verified"] if grid else []
    m3.main([str(csv_path), "--stage", stage, f"--{stage.replace('_', '-')}-handoff", paths[stage], *flags])
    report = json.loads(capsys.readouterr().out)
    assert stage in report and other not in report
    assert [v["races"] for v in report["partitions"].values()] == [6, 2, 2]
    assert json.loads((artifacts / f"{stage}_evaluation.json").read_bytes()) == report
    metadata = m3._metadata(artifacts / f"{stage}.joblib", stage)
    assert metadata["features"] == m3.features(stage)
    assert metadata["handoff_sha256"] == m3.sha256(paths[stage])
    assert all((artifacts / name).read_bytes() == body for name, body in untouched.items())
    race = history.loc[history.race_id.eq("race_9")].drop(columns=m3.TARGET)
    race.attrs.update(m2_handoffs={stage: paths[stage]}, grid_verified=grid)
    assert m3.predict_podium(race, stage).is_podium_pick.sum() == 3


def test_one_stage_still_requires_minimum_and_matching_approved_evidence(reviewed_history, tmp_path, monkeypatch):
    artifacts = tmp_path / "artifacts"
    monkeypatch.setattr(m3, "ARTIFACTS", artifacts)
    history = reviewed_history.copy()
    paths = history.attrs["m2_handoffs"]
    with pytest.raises(ValueError, match="ten reviewed races"):
        m3.train(history.loc[history.race_id.ne("race_9")], stage="post_qualifying")
    history.attrs["m2_handoffs"] = {"post_qualifying": paths["post_grid"]}
    with pytest.raises(ValueError, match="stage"):
        m3.train(history, stage="post_qualifying")
    path = tmp_path / "draft.json"
    draft = json.loads(Path(paths["post_qualifying"]).read_bytes())
    draft["approved_for_modeling"] = False
    path.write_text(json.dumps(draft), encoding="utf-8")
    history.attrs["m2_handoffs"] = {"post_qualifying": str(path)}
    with pytest.raises(ValueError, match="not explicitly approved"):
        m3.train(history, stage="post_qualifying")
    with pytest.raises(ValueError, match="grid_verified"):
        m3.train(history, stage="post_grid")
    assert not artifacts.exists()


@pytest.mark.parametrize("flags", [
    ["--post-qualifying-handoff", "qual.json"],
    ["--stage", "post_grid", "--post-grid-handoff", "grid.json"],
])
def test_cli_does_not_read_csv_when_required_stage_flags_are_missing(flags, monkeypatch):
    def unexpected_read(*args, **kwargs):
        pytest.fail("CSV read before CLI preflight")

    monkeypatch.setattr(pd, "read_csv", unexpected_read)
    with pytest.raises(SystemExit) as exc:
        m3.main(["missing.csv", *flags])
    assert exc.value.code == 2
