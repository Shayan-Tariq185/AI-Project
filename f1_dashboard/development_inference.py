"""Historical/custom-order inference for the separate development RF artifact.

This module never searches production artifact directories and never falls back
to production or demo predictions.
"""
from __future__ import annotations

from io import StringIO
import json
from pathlib import Path
import sys

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier

REPOSITORY = Path(__file__).resolve().parents[1]
MODELLING = REPOSITORY / "modelling"
if str(MODELLING) not in sys.path:
    sys.path.insert(0, str(MODELLING))

from podium_handoff import sha256

ARTIFACT_DIR = MODELLING / "artifacts" / "development" / "podium_2024_qualifying"
FEATURES = ["qualifying_position", "unclassified"]
CUSTOM_COLUMNS = ["driver_number", "driver_name", "qualifying_position"]


class DevelopmentArtifactError(ValueError):
    """Development artifact is absent, corrupt, incompatible or mislabeled."""


def load_experiment(directory: str | Path | None = None):
    directory = Path(ARTIFACT_DIR if directory is None else directory).resolve()
    metadata_path = directory / "metadata.json"
    model_path = directory / "qualifying_rank_rf.joblib"
    try:
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise DevelopmentArtifactError(
            "Experimental historical model is unavailable: missing or invalid development metadata"
        ) from exc
    if (metadata.get("artifact_type") != "EXPERIMENTAL_DEVELOPMENT_ONLY"
            or metadata.get("production_approved") is not False
            or metadata.get("features") != FEATURES
            or metadata.get("model_name") != "random_forest"
            or metadata.get("task") != "podium_retrospective_qualifying_rank"):
        raise DevelopmentArtifactError("Artifact is not the supported DEVELOPMENT ONLY qualifying-rank model")
    if metadata.get("reload_parity_verified") is not True:
        raise DevelopmentArtifactError("Experimental artifact lacks saved reload-parity verification")
    files = metadata.get("files")
    required_files = {"replay_features.csv", "replay_labels.csv", "evaluation.json",
                      "qualifying_rank_rf.joblib", "heldout_predictions.csv"}
    if not isinstance(files, dict) or set(files) != required_files:
        raise DevelopmentArtifactError("Experimental package file manifest is incomplete")
    for name, digest in files.items():
        path = directory / name
        if not path.is_file() or sha256(path) != digest:
            raise DevelopmentArtifactError(f"Experimental package hash mismatch: {name}")

    # Bind the copied replay rows back to the checked-in M2 draft used by the experiment.
    source_handoff = MODELLING / "data" / "handoffs_2024" / "post_qualifying" / "handoff.json"
    if not source_handoff.is_file() or sha256(source_handoff) != metadata.get("source_handoff_sha256"):
        raise DevelopmentArtifactError("Experimental artifact source handoff is missing or has changed")
    try:
        handoff = json.loads(source_handoff.read_text(encoding="utf-8"))
        expected = {row["relative_path"]: row["sha256"] for row in handoff["files"]}
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise DevelopmentArtifactError("Experimental source handoff is malformed") from exc
    source_features_path = MODELLING / "data" / "handoffs_2024" / "post_qualifying" / "features.csv"
    source_labels_path = MODELLING / "data" / "handoffs_2024" / "post_qualifying" / "labels.csv"
    if (sha256(source_features_path)
            != expected.get("features.csv")
            or sha256(source_labels_path)
            != expected.get("labels.csv")):
        raise DevelopmentArtifactError("Experimental source feature/label data has changed")

    try:
        model = joblib.load(model_path)
    except Exception as exc:  # trusted local artifact only, hash checked above
        raise DevelopmentArtifactError("Experimental sklearn artifact cannot be loaded") from exc
    if (not isinstance(model, RandomForestClassifier)
            or list(getattr(model, "classes_", [])) != [0, 1]
            or list(getattr(model, "feature_names_in_", [])) != FEATURES):
        raise DevelopmentArtifactError("Experimental artifact is not a fitted qualifying-rank RandomForestClassifier")

    try:
        features = pd.read_csv(directory / "replay_features.csv")
        labels = pd.read_csv(directory / "replay_labels.csv")
        evaluation = json.loads((directory / "evaluation.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise DevelopmentArtifactError("Experimental replay tables/evaluation are unreadable") from exc
    if list(features.columns) != ["race_id", "driver_number", "qualifying_position", "unclassified"]:
        raise DevelopmentArtifactError("Experimental replay feature schema mismatch")
    if list(labels.columns) != ["race_id", "driver_number", "is_podium_actual"]:
        raise DevelopmentArtifactError("Experimental replay label schema mismatch")
    keys = ["race_id", "driver_number"]
    if (features.duplicated(keys).any() or labels.duplicated(keys).any()
            or not features[keys].equals(labels[keys])
            or not labels.is_podium_actual.isin([0, 1]).all()
            or not labels.groupby("race_id").is_podium_actual.sum().eq(3).all()):
        raise DevelopmentArtifactError("Experimental replay identities or podium labels are invalid")
    source_features = pd.read_csv(source_features_path)
    source_labels = pd.read_csv(source_labels_path)
    expected_features = source_features[["race_id", "driver_number", "qualifying_position"]].copy()
    expected_features["unclassified"] = expected_features.qualifying_position.isna().astype(int)
    expected_features["qualifying_position"] = expected_features.qualifying_position.fillna(0).astype(int)
    expected_labels = source_labels[["race_id", "driver_number", "is_podium_actual"]].copy()
    for table in (features, expected_features, labels, expected_labels):
        table["driver_number"] = table.driver_number.astype(int)
    features = features.sort_values(keys).reset_index(drop=True)
    expected_features = expected_features.sort_values(keys).reset_index(drop=True)
    labels = labels.sort_values(keys).reset_index(drop=True)
    expected_labels = expected_labels.sort_values(keys).reset_index(drop=True)
    try:
        pd.testing.assert_frame_equal(features, expected_features, check_dtype=False)
        pd.testing.assert_frame_equal(labels, expected_labels, check_dtype=False)
    except AssertionError as exc:
        raise DevelopmentArtifactError("Experimental replay rows differ from the hashed source tables") from exc
    split_by_race = {}
    for split in ("train", "validation", "test"):
        for race_id in metadata.get(f"{split}_races", []):
            if race_id in split_by_race:
                raise DevelopmentArtifactError("Experimental race split overlap")
            split_by_race[race_id] = split
    if set(split_by_race) != set(features.race_id) or len(features) != 239:
        raise DevelopmentArtifactError("Experimental replay race coverage differs from artifact metadata")
    if set(metadata.get("test_races", [])) != set(evaluation.get("partitions", {}).get("test", [])):
        raise DevelopmentArtifactError("Experimental held-out race list differs from evaluation")
    return {"directory": directory, "metadata": metadata, "model": model,
            "features": features, "labels": labels, "evaluation": evaluation,
            "split_by_race": split_by_race}


def validate_custom_order(text: str) -> pd.DataFrame:
    """Parse CSV columns driver_number,driver_name,qualifying_position.

    Blank qualifying_position denotes an explicitly unclassified driver; it is
    represented by the experiment's documented indicator, never a fake rank.
    """
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Enter qualifying-order CSV rows before predicting.")
    try:
        data = pd.read_csv(StringIO(text), dtype={"driver_name": "string"})
    except (pd.errors.ParserError, ValueError) as exc:
        raise ValueError("Could not parse qualifying-order CSV.") from exc
    if list(data.columns) != CUSTOM_COLUMNS or data.empty:
        raise ValueError("CSV header must be exactly driver_number,driver_name,qualifying_position.")
    if data.driver_number.isna().any() or data.driver_number.duplicated().any():
        raise ValueError("Driver numbers must be present and unique.")
    numbers = pd.to_numeric(data.driver_number, errors="coerce")
    if numbers.isna().any() or (numbers < 1).any() or (numbers % 1 != 0).any():
        raise ValueError("Driver numbers must be positive integers.")
    data.driver_number = numbers.astype(int)
    if data.driver_number.duplicated().any():
        raise ValueError("Driver numbers must be unique after numeric normalization.")
    if data.driver_name.isna().any() or data.driver_name.str.strip().eq("").any():
        raise ValueError("Every driver needs a nonempty name.")
    if data.driver_name.str.casefold().duplicated().any():
        raise ValueError("Driver names must be unique in this field.")
    raw_positions = data.qualifying_position
    explicit_blank = raw_positions.isna() | raw_positions.astype(str).str.strip().eq("")
    positions = pd.to_numeric(raw_positions, errors="coerce")
    if (positions.isna() & ~explicit_blank).any():
        raise ValueError("Qualifying ranks must be positive integers or explicitly blank for unclassified drivers.")
    ranked = positions.notna()
    if ranked.sum() < 3:
        raise ValueError("At least three drivers need verified numeric qualifying positions.")
    if ((positions[ranked] < 1).any() or (positions[ranked] % 1 != 0).any()
            or positions[ranked].duplicated().any() or positions[ranked].max() > len(data)):
        raise ValueError("Classified qualifying positions must be unique positive integers.")
    data["qualifying_position"] = positions.fillna(0).astype(int)
    data["unclassified"] = (~ranked).astype(int)
    return data[["driver_number", "driver_name", *FEATURES]]


def predict(model, drivers: pd.DataFrame) -> pd.DataFrame:
    forbidden = {"is_podium_actual", "finishing_position", "grid_position",
                 "starting_grid", "race_result"} & set(getattr(drivers, "columns", []))
    if forbidden:
        raise ValueError(f"Post-race/grid fields are forbidden in experimental prediction: {sorted(forbidden)}")
    if (not isinstance(drivers, pd.DataFrame)
            or not {"driver_number", "driver_name", *FEATURES}.issubset(drivers.columns)
            or len(drivers) < 3):
        raise ValueError("Prediction requires at least three validated drivers and qualifying features.")
    matrix = drivers[FEATURES]
    probabilities = model.predict_proba(matrix)[:, list(model.classes_).index(1)]
    if not np.isfinite(probabilities).all():
        raise ValueError("Experimental model returned invalid probabilities.")
    result = drivers[["driver_number", "driver_name"]].copy()
    result["podium_probability"] = probabilities
    result = result.sort_values(["podium_probability", "driver_number"], ascending=[False, True]).reset_index(drop=True)
    result["predicted_rank"] = np.arange(1, len(result) + 1)
    result["is_podium_pick"] = result.predicted_rank <= 3
    return result


def historical_race(experiment: dict, race_id: str):
    if race_id not in experiment["split_by_race"]:
        raise ValueError(f"Unsupported historical race: {race_id}")
    source = experiment["features"].loc[experiment["features"].race_id.eq(race_id)].copy()
    names_path = MODELLING / "data" / "handoffs_2024" / "post_qualifying" / "features.csv"
    names = pd.read_csv(names_path).loc[:, ["race_id", "driver_number", "driver_name"]]
    source = source.merge(names, on=["race_id", "driver_number"], how="left", validate="one_to_one")
    if source.driver_name.isna().any():
        raise DevelopmentArtifactError("Historical replay names do not match the checked-in source table")
    predictions = predict(experiment["model"], source)
    # Outcome labels are joined only after prediction and are only for a separate evaluation display.
    labels = experiment["labels"].loc[experiment["labels"].race_id.eq(race_id)]
    ranked = source.loc[source.unclassified.eq(0)].sort_values(["qualifying_position", "driver_number"])
    baseline = ranked.head(3).driver_number.astype(int).tolist()
    actual = labels.loc[labels.is_podium_actual.eq(1), "driver_number"].astype(int).tolist()
    return {"race_id": race_id, "split": experiment["split_by_race"][race_id],
            "predictions": predictions, "baseline_driver_numbers": baseline,
            "actual_podium_driver_numbers": sorted(actual)}


def smoke(directory: str | Path | None = None):
    experiment = load_experiment(directory)
    race_id = experiment["metadata"]["test_races"][0]
    result = historical_race(experiment, race_id)
    if result["split"] != "test" or len(result["predictions"].loc[lambda d: d.is_podium_pick]) != 3:
        raise DevelopmentArtifactError("Historical held-out smoke inference failed")
    return {"status": "DEVELOPMENT ONLY - HISTORICAL TEST REPLAY",
            "race_id": race_id, "split": result["split"],
            "predicted_driver_numbers": result["predictions"].loc[
                result["predictions"].is_podium_pick, "driver_number"].astype(int).tolist(),
            "qualifying_baseline_driver_numbers": result["baseline_driver_numbers"],
            "actual_podium_driver_numbers": result["actual_podium_driver_numbers"]}


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--smoke", action="store_true", required=True)
    parser.add_argument("--artifact-dir", type=Path, default=ARTIFACT_DIR)
    args = parser.parse_args()
    print(json.dumps(smoke(args.artifact_dir), indent=2))
