"""Validation-only sensitivity analysis for the existing development RF."""
import argparse
import json
from pathlib import Path

from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.pipeline import make_pipeline

from development_podium import MODEL_COLUMNS, chronological_parts, evaluate, evidence_rows
from m3 import FOREST_PARAMETERS
from podium_handoff import TARGET, utc


def assess(packets, cache):
    data, race_times, evidence, digest = evidence_rows(packets, cache)
    splits = chronological_parts(race_times)
    train_races, validation_races = splits["train"], splits["validation"]
    label_bound = max(utc(evidence[r]["final_result_archive_upper_bound_utc"], "Label bound") for r in train_races)
    forecast_bound = min(utc(evidence[r]["development_landmark_utc"], "Forecast landmark") for r in validation_races)
    if label_bound >= forecast_bound:
        raise ValueError("Development training labels do not predate validation")
    train = data[data.race_id.isin(train_races)]
    validation = data[data.race_id.isin(validation_races)]
    variants = [
        ("fixed", {}, MODEL_COLUMNS),
        ("shallower", {"max_depth": 2}, MODEL_COLUMNS),
        ("larger_leaves", {"min_samples_leaf": 6}, MODEL_COLUMNS),
        ("rank_only_ablation", {}, ["qualifying_position"]),
    ]
    results = {}
    for name, changes, selected in variants:
        params = {**FOREST_PARAMETERS, **changes}
        model = make_pipeline(
            ColumnTransformer([("selected", "passthrough", selected)]),
            RandomForestClassifier(**params),
        ).fit(train[MODEL_COLUMNS], train[TARGET])
        prior = float(train[TARGET].mean())
        results[name] = {
            "settings": params, "features": selected,
            "training_resubstitution": evaluate(model, train, train_races, prior),
            "validation": evaluate(model, validation, validation_races, prior),
        }
    return {
        "status": "DEVELOPMENT ONLY - VALIDATION SENSITIVITY - NO MODEL SELECTED",
        "draft_handoff_sha256": digest, "train_weekends": train_races,
        "validation_weekends": validation_races, "variants": results,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--development-only", action="store_true", required=True)
    parser.add_argument("--packets", type=Path, required=True)
    parser.add_argument("--fia-cache", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(assess(args.packets, args.fia_cache), indent=2, allow_nan=False))
