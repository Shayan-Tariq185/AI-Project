"""Integrity and release gate checks for the real-data review packet."""
import json
from pathlib import Path

import pandas as pd
import pytest

import m3
from podium_handoff import IDENTITY, KEYS, TARGET, sha256

ROOT = Path(__file__).resolve().parent / "data"
PACKAGE = ROOT / "first_release_2024"


def test_review_packet_hashed_schema_and_training_gate(tmp_path, monkeypatch):
    path = PACKAGE / "handoff.json"
    h = json.loads(path.read_bytes())
    for entry in h["files"]:
        content = PACKAGE / entry["relative_path"]
        assert sha256(content) == entry["sha256"]
        table = pd.read_csv(content) if content.suffix == ".csv" else pd.DataFrame([json.loads(content.read_bytes())])
        assert list(table) == entry["ordered_columns"] and len(table) == entry["row_count"]
    features = pd.read_csv(PACKAGE / "features.csv")
    labels = pd.read_csv(PACKAGE / "labels.csv")
    assert list(features) == IDENTITY + m3.features("post_qualifying")
    assert list(labels) == KEYS + [TARGET]
    pd.testing.assert_frame_equal(features[KEYS], labels[KEYS])
    assert len(features) == 239
    assert labels.groupby("race_id")[TARGET].sum().eq(3).all()
    assert h["approved_for_modeling"] is False and h["reviewer"] == "" and h["reviewed_at_utc"] is None
    assert len(h["races"]) == 12 and all(not r["prediction_cutoffs_utc"] for r in h["races"])
    workflow = features.merge(labels, on=KEYS, validate="one_to_one")
    workflow["race_date"] = workflow.race_id.map({r["race_id"]: r["race_start_utc"] for r in h["races"]})
    workflow.attrs["m2_handoff_path"] = str(path)
    monkeypatch.setattr(m3, "ARTIFACTS", tmp_path / "artifacts")
    with pytest.raises(ValueError, match="not explicitly approved"):
        m3.train(workflow, stage="post_qualifying")
    assert not m3.ARTIFACTS.exists()


def test_lap_quarantine_covers_exact_retained_set():
    table = pd.read_csv(PACKAGE / "lap_quarantine.csv")
    audit = pd.read_csv(ROOT / "lap/lap_candidate_audit.csv")
    assert len(table) == 1900 and table.example_id.is_unique
    assert table.disposition.eq("quarantine").all()
    assert set(table.example_id) == set(audit.loc[audit.candidate_disposition.eq("hold_for_review"), "example_id"])
    assert all(len(json.loads(text)) == 4 for text in table.blockers)
