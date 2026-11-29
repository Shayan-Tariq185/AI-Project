"""Guardrails for the metrics-only qualifying experiment."""
from types import SimpleNamespace
from pathlib import Path

import pandas as pd
import pytest

from development_podium import (chronological_parts, development_output_path,
                                official_ranks, publication_upper_bound)


def test_official_qualifying_preserves_absence_and_rejects_ambiguous_ranks():
    report = """  1  63  George Russell
  2   4  Lando Norris
 DQ  27  Nico Hulkenberg
 NOT CLASSIFIED - 107% TIME 1:34.001
     24  Zhou Guanyu
 POLE POSITION LAP
      1  Test header value
"""
    assert official_ranks(report) == ({63: 1, 4: 2}, {24, 27})
    with pytest.raises(ValueError, match="Ambiguous"):
        official_ranks("1 63 George Russell\n1 4 Lando Norris")


def test_publication_bound_and_distinct_whole_weekends():
    document = SimpleNamespace(displayed_timezone_token="CET", displayed_published_date="01.03.24 20:46")
    assert publication_upper_bound(document) == pd.Timestamp("2024-03-01T20:47:00Z")
    document.displayed_timezone_token = "unknown"
    with pytest.raises(ValueError, match="clock"):
        publication_upper_bound(document)
    starts = {f"race{i}": pd.Timestamp("2024-01-01T00:00Z") + pd.Timedelta(days=i)
              for i in reversed(range(12))}
    parts = chronological_parts(starts)
    assert list(map(len, parts.values())) == [7, 2, 3]
    assert [race for part in parts.values() for race in part] == [f"race{i}" for i in range(12)]
    starts["race0"] = starts["race1"]
    with pytest.raises(ValueError, match="distinct"):
        chronological_parts(starts)


def test_experimental_artifact_output_cannot_target_production(tmp_path):
    with pytest.raises(ValueError, match="dedicated development directory"):
        development_output_path(tmp_path / "artifacts" / "v2" / "podium")
    allowed = development_output_path(
        Path(__file__).resolve().parent / "artifacts" / "development" / "test-output")
    assert allowed.parts[-3:] == ("artifacts", "development", "test-output")
