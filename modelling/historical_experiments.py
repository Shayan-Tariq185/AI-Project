"""Train and verify retrospective podium and practice-lap models."""
import argparse
from hashlib import sha256
from importlib.metadata import version
import json
from pathlib import Path
import platform

import joblib
import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LinearRegression
from sklearn.metrics import (average_precision_score, brier_score_loss, f1_score,
                             mean_absolute_error, median_absolute_error, precision_score,
                             r2_score, recall_score, root_mean_squared_error)
from sklearn.pipeline import Pipeline, make_pipeline
from sklearn.preprocessing import OneHotEncoder, PolynomialFeatures, StandardScaler

from modelling.supplemental_evaluation import evaluate_lap_support, joint_lap_support, rf_comparison
from modelling.historical_data import DATA, KEYS, LAP_FEATURES, RF_FEATURES, build_tables, digest


OUTPUT = Path(__file__).resolve().parent / "artifacts" / "academic_v1"
DEPENDENCIES = ("scikit-learn", "pandas", "numpy", "scipy", "joblib")
SCHEMA = "academic-history-v1"
RELEASE_NEWLINE = "\r\n"


def write_json(path, payload):
    path.write_text(json.dumps(payload, indent=2, allow_nan=False) + "\n",
                    encoding="utf-8", newline=RELEASE_NEWLINE)


def source_manifest_digest():
    # Preserve the provenance of the original Windows release on LF checkouts.
    raw = (DATA / "manifest.json").read_bytes()
    release_bytes = raw.replace(b"\r\n", b"\n").replace(b"\n", b"\r\n")
    return sha256(release_bytes).hexdigest()


def split_races(frame):
    races = frame[["race_id", "race_start_utc"]].drop_duplicates().sort_values("race_start_utc")
    if races.race_id.duplicated().any() or len(races) < 12 or races.race_start_utc.duplicated().any():
        raise ValueError("Insufficient or ambiguous chronology")
    ids = races.race_id.tolist()
    # Fixed season boundary, then split 2024 at its midseason break.
    groups = {
        "train": [r for r in ids if r.startswith("2023-")],
        "validation": races.loc[races.race_start_utc.between("2024-01-01", "2024-08-01"), "race_id"].tolist(),
        "test": races.loc[races.race_start_utc.gt("2024-08-01"), "race_id"].tolist(),
    }
    if not all(groups.values()) or sum(map(len, groups.values())) != len(ids):
        raise ValueError("Expected only 2023–2024 completion dates")
    return groups, {split: frame.loc[frame.race_id.isin(group)].copy() for split, group in groups.items()}


def forest(depth, leaf):
    return make_pipeline(
        SimpleImputer(strategy="median", add_indicator=True, keep_empty_features=True),
        RandomForestClassifier(n_estimators=300, max_depth=depth, min_samples_leaf=leaf,
                               random_state=42, n_jobs=1),
    )


def top_flags(frame, column, ascending):
    ordered = frame.sort_values([column, "driver_number"], ascending=[ascending, True], na_position="last")
    return frame.index.isin(ordered.groupby("race_id", sort=False).head(3).index)


def rf_metrics(frame, picks, scores=None):
    y = frame.podium
    totals = (picks * y).groupby(frame.race_id).sum()
    result = {"correct_picks_per_race": float(totals.mean()), "exact_three_rate": float(totals.eq(3).mean()),
              "per_race_correct": {key: int(value) for key, value in totals.items()},
              "precision_at_3": float(precision_score(y, picks)),
              "recall_at_3": float(recall_score(y, picks)), "f1_at_3": float(f1_score(y, picks))}
    if scores is not None:
        result.update(average_precision=float(average_precision_score(y, scores)),
                      brier=float(brier_score_loss(y, scores)))
    return result


def train_rf(stage, frame, output):
    features = RF_FEATURES[stage]
    groups, splits = split_races(frame)
    train, validation = splits["train"], splits["validation"]
    models, tuning = {}, {}
    for name, inputs in (("rich_rf", features), ("rank_only_rf", ["qualifying_position"])):
        candidates = []
        for depth, leaf in ((3, 3), (5, 3), (None, 3), (5, 8)):
            model = forest(depth, leaf).fit(train[inputs], train.podium)
            scores = model.predict_proba(validation[inputs])[:, 1]
            candidate = validation.assign(score=scores)
            metrics = rf_metrics(candidate, top_flags(candidate, "score", False), scores)
            candidates.append((depth, leaf, metrics, model))
        best = max(candidates, key=lambda c: (c[2]["correct_picks_per_race"], c[2]["average_precision"],
                                             -c[2]["brier"]))
        models[name] = best[3]
        tuning[name] = {"selected": [best[0], best[1]],
                        "candidates": [{"depth": d, "leaf": l, **m} for d, l, m, _ in candidates]}
    # Freeze the full model's validation-selected settings for every ablation.
    depth, leaf = tuning["rich_rf"]["selected"]
    omitted = {"without_practice": {"practice_gap_seconds"},
               "without_weather": {f for f in features if f.endswith(("temp_c", "rainfall"))}}
    if stage == "post_grid":
        omitted["without_grid"] = {"grid_position", "pit_lane"}
    ablations = {}
    for name, drop in omitted.items():
        inputs = [field for field in features if field not in drop]
        ablations[name] = (inputs, forest(depth, leaf).fit(train[inputs], train.podium))
    results = {}
    for split in ("validation", "test"):
        rows = splits[split].copy()
        results[split] = {}
        for name, inputs in (("rich_rf", features), ("rank_only_rf", ["qualifying_position"])):
            rows[f"{name}_score"] = models[name].predict_proba(rows[inputs])[:, 1]
            picks = top_flags(rows, f"{name}_score", False)
            rows[f"{name}_pick"] = picks
            results[split][name] = rf_metrics(rows, picks, rows[f"{name}_score"])
        for field in ("qualifying_position", "grid_position"):
            if field in features:
                picks = top_flags(rows, field, True)
                rows[f"{field}_pick"] = picks
                results[split][field] = rf_metrics(rows, picks)
        if split == "test":
            evaluation_rows = rows.copy()
            evaluation = results[split].copy()
            for name, (inputs, model) in ablations.items():
                scores = model.predict_proba(rows[inputs])[:, 1]
                picks = top_flags(rows.assign(score=scores), "score", False)
                evaluation_rows[f"{name}_pick"] = picks
                evaluation[name] = rf_metrics(rows, picks, scores)
            write_json(output / "supplemental_evaluation.json", {
                **rf_comparison(evaluation_rows, evaluation),
                "ablation_metrics": {name: evaluation[name] for name in ablations},
                "ablation_inputs": {name: inputs for name, (inputs, _) in ablations.items()},
                "fixed_depth_leaf": [depth, leaf],
            })
        rows.to_csv(output / f"{split}_predictions.csv", index=False, lineterminator=RELEASE_NEWLINE)
    frame[KEYS + ["race_start_utc", "driver_name", *features]].to_csv(
        output / "inputs.csv", index=False, lineterminator=RELEASE_NEWLINE)
    frame[KEYS + ["podium"]].to_csv(output / "labels.csv", index=False, lineterminator=RELEASE_NEWLINE)
    joblib.dump(models["rank_only_rf"], output / "matched_rank_only.joblib", compress=3)
    return models["rich_rf"], features, groups, results, tuning, {}


def regression(quadratic):
    age = make_pipeline(PolynomialFeatures(2, include_bias=False), StandardScaler()) if quadratic else StandardScaler()
    return Pipeline([
        ("features", ColumnTransformer([
            ("categories", OneHotEncoder(drop="first", handle_unknown="ignore"), ["circuit", "compound"]),
            ("age", age, ["tyre_age_laps"]),
            ("temperature", StandardScaler(), ["track_temperature_c"]),
        ])),
        ("regression", LinearRegression()),
    ])


def lr_metrics(y, prediction):
    return dict(n=len(y), mae=float(mean_absolute_error(y, prediction)),
                rmse=float(root_mean_squared_error(y, prediction)),
                r2=float(r2_score(y, prediction)) if len(y) > 1 and y.nunique() > 1 else None,
                median_ae=float(median_absolute_error(y, prediction)), bias=float(np.mean(prediction - y)))


def train_lr(frame, output):
    frame.to_csv(output / "lap_cohort_review.csv", index=False, lineterminator=RELEASE_NEWLINE)
    groups, splits = split_races(frame.loc[~frame.slow_for_review])
    train, validation = splits["train"], splits["validation"]
    support = train.groupby("circuit").agg(
        age_min=("tyre_age_laps", "min"), age_max=("tyre_age_laps", "max"),
        temp_min=("track_temperature_c", "min"), temp_max=("track_temperature_c", "max"),
        compounds=("compound", lambda series: sorted(set(series))),
    ).to_dict(orient="index")
    joint = joint_lap_support(train)
    coverage = {}
    candidates = []
    known_validation = validation.loc[validation.circuit.isin(support)]
    for quadratic in (False, True):
        model = regression(quadratic).fit(train[LAP_FEATURES], train.duration_s)
        estimate = model.predict(known_validation[LAP_FEATURES])
        candidates.append((lr_metrics(known_validation.duration_s, estimate), quadratic, model))
    _, quadratic, model = min(candidates, key=lambda item: item[0]["mae"])
    tuning = {"quadratic_age": quadratic, "candidates": [{"quadratic_age": q, **m} for m, q, _ in candidates]}
    mean_by_circuit = train.groupby("circuit").duration_s.mean()
    results = {}
    for split in ("validation", "test"):
        rows = splits[split].copy()
        supported = rows.circuit.isin(support)
        rows["prediction_s"] = np.nan
        rows.loc[supported, "prediction_s"] = model.predict(rows.loc[supported, LAP_FEATURES])
        rows["train_circuit_mean_s"] = rows.circuit.map(mean_by_circuit).fillna(train.duration_s.mean())
        rows["train_global_mean_s"] = train.duration_s.mean()
        evaluated = rows.loc[supported]
        skipped = rows.loc[~supported]
        covered = lr_metrics(evaluated.duration_s, evaluated.prediction_s)
        errors = (evaluated.duration_s - evaluated.prediction_s).abs()
        results[split] = {
            "supported_circuit_lr": covered,
            "supported_train_circuit_mean": lr_metrics(evaluated.duration_s, evaluated.train_circuit_mean_s),
            "supported_train_global_mean": lr_metrics(evaluated.duration_s, evaluated.train_global_mean_s),
            "unseen_circuits": sorted(skipped.circuit.unique()),
            "unseen_laps": len(skipped),
            "unseen_train_global_mean": lr_metrics(skipped.duration_s, skipped.train_global_mean_s) if len(skipped) else None,
            "absolute_error_p90_s": float(errors.quantile(.90)),
            "by_circuit": {k: lr_metrics(g.duration_s, g.prediction_s) for k, g in evaluated.groupby("circuit")},
            "by_compound": {k: lr_metrics(g.duration_s, g.prediction_s) for k, g in evaluated.groupby("compound")},
        }
        rows.to_csv(output / f"{split}_predictions.csv", index=False, lineterminator=RELEASE_NEWLINE)
        coverage[split] = {
            "legacy_marginal": evaluate_lap_support(rows, support),
            "joint_ui": evaluate_lap_support(rows, support, joint=joint),
        }
    write_json(output / "supplemental_evaluation.json", coverage)
    write_json(output / "joint_support.json", joint)
    return model, LAP_FEATURES, groups, results, tuning, support


def load_artifact(directory, stage):
    root = directory / stage
    metadata = json.loads((root / "metadata.json").read_text(encoding="utf-8"))
    expected = LAP_FEATURES if stage == "lap" else RF_FEATURES[stage]
    if (metadata["schema"] != SCHEMA or metadata["stage"] != stage or metadata["features"] != expected
            or metadata["dependencies"] != {name: version(name) for name in DEPENDENCIES}):
        raise ValueError("Experimental schema or model dependencies do not match")
    required = {"model.joblib", "validation_predictions.csv", "test_predictions.csv"}
    if stage != "lap":
        required.update({"inputs.csv", "labels.csv", "matched_rank_only.joblib"})
    if not required <= metadata["hashes"].keys():
        raise ValueError("Experimental artifact manifest is incomplete")
    for name, expected_digest in metadata["hashes"].items():
        if Path(name).name != name or digest(root / name) != expected_digest:
            raise ValueError(f"Experimental artifact hash mismatch for {name}")
    model = joblib.load(root / "model.joblib")
    cls = LinearRegression if stage == "lap" else RandomForestClassifier
    if not isinstance(model.steps[-1][1], cls) or list(model.feature_names_in_) != expected:
        raise ValueError("Experimental estimator does not match the feature contract")
    return model, metadata


def train(output):
    tables, exclusions = build_tables()
    output.mkdir(parents=True, exist_ok=True)
    write_json(output / "source_exclusions.json", exclusions)
    for stage, table in tables.items():
        root = output / stage
        root.mkdir(exist_ok=True)
        if root.joinpath("metadata.json").exists():
            root.joinpath("metadata.json").unlink()
        result = train_lr(table, root) if stage == "lap" else train_rf(stage, table, root)
        model, features, groups, metrics, tuning, support = result
        joblib.dump(model, root / "model.joblib", compress=3)
        manifest = {"schema": SCHEMA, "stage": stage, "features": features, "groups": groups,
                    "scope": "Retrospective academic development. Historical publication timing unverified.",
                    "target": "dry clean practice flying lap duration in seconds" if stage == "lap" else "top-three race classification",
                    "rows": len(table), "training_support": support, "tuning": tuning, "metrics": metrics,
                    "missing_counts": {k: int(v) for k, v in table[features].isna().sum().items()},
                    "python": platform.python_version(), "dependencies": {k: version(k) for k in DEPENDENCIES},
                    "source_manifest_sha256": source_manifest_digest(),
                    "hashes": {p.name: digest(p) for p in sorted(root.iterdir())
                               if p.suffix in {".csv", ".joblib", ".json"} and p.name != "metadata.json"}}
        write_json(root / "metadata.json", manifest)
        print(f"{stage}: {len(table)} source rows, race split {[len(s) for s in groups.values()]}", flush=True)


def verify(output):
    for stage in (*RF_FEATURES, "lap"):
        model, meta = load_artifact(output, stage)
        for split in ("validation", "test"):
            rows = pd.read_csv(output / stage / f"{split}_predictions.csv", float_precision="round_trip")
            if stage == "lap":
                rows = rows.loc[rows.prediction_s.notna()]
                score = model.predict(rows[meta["features"]])
                expected = rows.prediction_s
            else:
                score = model.predict_proba(rows[meta["features"]])[:, 1]
                expected = rows.rich_rf_score
            np.testing.assert_allclose(score, expected, atol=1e-10, rtol=0)
        print(f"{stage}: saved validation and test prediction parity")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=OUTPUT)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    (verify if args.verify else train)(args.output)


if __name__ == "__main__":
    main()
