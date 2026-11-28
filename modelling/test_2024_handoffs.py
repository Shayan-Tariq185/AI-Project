"""Integrity checks for the real-data draft packets, with no fitting."""
import json
from pathlib import Path

import pandas as pd
import pytest

import lap_handoff
import m3
from podium_handoff import IDENTITY, KEYS, TARGET, sha256, verify

ROOT = Path(__file__).resolve().parent / "data"
PACKETS = ROOT / "handoffs_2024"


@pytest.mark.parametrize("stage", m3.STAGES)
def test_podium_draft_packet(stage):
    directory = PACKETS / stage
    path = directory / "handoff.json"
    handoff = json.loads(path.read_bytes())
    features = pd.read_csv(directory / "features.csv")
    labels = pd.read_csv(directory / "labels.csv")
    assert handoff["approved_for_modeling"] is False
    assert handoff["reviewer"] == "" and handoff["reviewed_at_utc"] is None
    assert len(features) == 239 and features.race_id.nunique() == 12
    assert list(features) == IDENTITY + m3.features(stage)
    assert list(labels) == KEYS + [TARGET]
    pd.testing.assert_frame_equal(features[KEYS], labels[KEYS])
    assert not labels.duplicated(KEYS).any()
    assert labels.groupby("race_id")[TARGET].sum().eq(3).all()
    starts = [pd.Timestamp(item["race_start_utc"]) for item in handoff["races"]]
    assert starts == sorted(set(starts))
    for entry in handoff["files"]:
        evidence = directory / entry["relative_path"]
        assert sha256(evidence) == entry["sha256"]
        table = pd.read_csv(evidence) if evidence.suffix == ".csv" else pd.DataFrame([json.loads(evidence.read_bytes())])
        assert list(table) == entry["ordered_columns"]
        assert len(table) == entry["row_count"]
    if stage == "post_grid":
        pit = features[features.grid_position.isna()]
        assert set(map(tuple, pit[KEYS].to_numpy())) == {
            ("2024_austria_gp", 24), ("2024_great_britain_gp", 11),
            ("2024_australia_gp", 24), ("2024_china_gp", 2),
            ("2024_canada_gp", 24), ("2024_canada_gp", 77), ("2024_spain_gp", 23)}
    quality = json.loads((directory / "quality.json").read_bytes())
    assert len(quality["full_numeric_grid_candidates"]) == 6
    assert {"2024_belgium_gp", "2024_singapore_gp"} <= set(quality["full_numeric_grid_candidates"])
    features.attrs["m2_handoff_path"] = str(path)
    with pytest.raises(ValueError, match="not explicitly approved"):
        verify(features, stage, m3.features(stage))


def test_investigation_and_lap_quarantine():
    issues = pd.read_csv(PACKETS / "audit/issue_investigation.csv")
    events = pd.read_csv(PACKETS / "audit/qualifying_event_investigation.csv")
    assert len(issues) == 84 and len(events) == 53
    assert all(table.review_status.eq("unresolved").all() for table in (issues, events))
    assert events["raw_message_rows"].notna().all()
    assert events["matched_lap_rows"].eq(1).sum() == 48
    lap = ROOT / "lap"
    audit = pd.read_csv(lap / "lap_candidate_audit.csv")
    assert len(audit) == 2116 and audit.example_id.is_unique
    assert audit.disposition.eq("quarantine").all()
    assert audit.structural_exceptions.notna().sum() == 216
    assert audit.at_or_after_end_signal.sum() == 216
    assert audit.candidate_disposition.eq("hold_for_review").sum() == 1900
    assert set(audit.example_id) == set(pd.read_csv(lap / "lap_features.csv").example_id)
    with pytest.raises(ValueError, match="not explicitly approved"):
        lap_handoff.load_package(lap / "handoff.json")


def test_fia_review_evidence_does_not_set_cutoffs_or_approvals():
    audit = PACKETS / "audit"
    timeline = pd.read_csv(audit / "stage_cutoff_evidence.csv")
    comparisons = pd.read_csv(audit / "fia_classification_comparison.csv")
    events = pd.read_csv(audit / "qualifying_event_review.csv")
    issues = pd.read_csv(audit / "podium_issue_review.csv")
    assert len(timeline) == 24 and timeline.verified_stage_cutoff_utc.isna().all()
    assert timeline.official_documents.notna().all()
    assert len(comparisons) == 12 and comparisons.fia_final_podium_matches.all()
    assert comparisons.fia_classified_position_conflict_cars.isna().all()
    assert len(events) == 53 and events.duration_join_conflict.sum() == 38
    assert events.fia_decision_corroborates.sum() == 48
    assert len(issues) == 84 and issues.evidence_class.notna().all()
    for table in (events, issues):
        assert table.review_status.eq("unresolved").all()
        assert table[["reviewer", "reviewed_at_utc"]].isna().all().all()
