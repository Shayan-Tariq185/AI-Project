"""Development-only retrospective on FIA final qualifying rank.

By default writes metrics only; an optional output path persists a separate
experimental artifact under artifacts/development/.
"""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import re

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import average_precision_score, brier_score_loss

from m3 import FOREST_PARAMETERS, versions
from podium_handoff import KEYS, TARGET, sha256, utc
from review_2024_fia import classification

MODEL_COLUMNS = ["qualifying_position", "unclassified"]


def development_output_path(path):
    destination = Path(path).resolve()
    allowed = (Path(__file__).resolve().parent / "artifacts" / "development").resolve()
    if not destination.is_relative_to(allowed):
        raise ValueError(f"Experimental artifacts must stay under the dedicated development directory: {allowed}")
    return destination


def checked_file(path, digest):
    if sha256(path) != digest:
        raise ValueError(f"Evidence hash mismatch: {path}")
    return path


def publication_upper_bound(document):
    """Latest UTC bound for the FIA archive's CET/CEST display conventions."""
    if document.displayed_timezone_token != "CET":
        raise ValueError("Unsupported FIA publication clock token")
    # Treating the displayed clock as UTC is later than interpreting it as UTC+1/+2.
    return pd.Timestamp(datetime.strptime(document.displayed_published_date, "%d.%m.%y %H:%M"),
                        tz=timezone.utc) + pd.Timedelta(minutes=1)


def text_document(cache, document):
    pdf = checked_file(cache / document.cache_name, document.pdf_sha256)
    text_path = pdf.with_suffix(".txt")
    return text_path.read_text(encoding="utf-8"), {
        "url": document.document_url, "pdf_sha256": document.pdf_sha256,
        "layout_text_sha256": sha256(text_path),
    }


def official_ranks(text):
    positions = classification(text)
    ranks = {car: place for place, cars in positions.items() for car in cars}
    for place, cars in positions.items():
        if len(cars) != 1 or any(ranks[car] != place for car in cars):
            raise ValueError("Ambiguous FIA qualifying positions")
    unclassified = {int(car) for car in re.findall(r"^[ \t]*DQ[ \t]+(\d{1,2})[ \t]+[A-Z]", text, re.M)}
    sections = re.split(r"NOT CLASSIFIED[^\n]*\n", text, maxsplit=1)
    if len(sections) == 2:
        tail = sections[1].split("POLE POSITION LAP", 1)[0]
        unclassified.update(int(car) for car in re.findall(r"^[ \t]+(\d{1,2})[ \t]+[A-Z]", tail, re.M))
    if unclassified & ranks.keys():
        raise ValueError("FIA qualifying car appears as both ranked and unclassified")
    return ranks, unclassified


def evidence_rows(root, cache):
    stage = root / "post_qualifying"
    handoff_path = stage / "handoff.json"
    handoff = json.loads(handoff_path.read_bytes())
    manifest = {entry["relative_path"]: entry["sha256"] for entry in handoff["files"]}
    features = pd.read_csv(checked_file(stage / "features.csv", manifest["features.csv"])).loc[
        :, KEYS + ["qualifying_position"]]
    labels = pd.read_csv(checked_file(stage / "labels.csv", manifest["labels.csv"]))
    data = features.merge(labels, on=KEYS, validate="one_to_one", how="outer", indicator=True)
    if not data["_merge"].eq("both").all() or not data[TARGET].isin((0, 1)).all():
        raise ValueError("Feature and label rosters differ or labels are not binary")
    docs = pd.read_csv(root / "audit/fia_document_index.csv")
    race_times = {race["race_id"]: utc(race["race_start_utc"], "race start") for race in handoff["races"]}
    if set(race_times) != set(data.race_id):
        raise ValueError("Race starts and feature keys differ")
    anchors = {}
    for race_id, frame in data.groupby("race_id"):
        q, = docs.loc[docs.race_id.eq(race_id) & docs.kind.eq("qualifying")].itertuples(index=False)
        result, = docs.loc[docs.race_id.eq(race_id) & docs.kind.eq("race")].itertuples(index=False)
        q_text, q_src = text_document(cache, q)
        result_text, result_src = text_document(cache, result)
        bound = publication_upper_bound(q)
        landmark = race_times[race_id] - pd.Timedelta(hours=1)
        if bound >= landmark:
            raise ValueError(f"FIA qualifying cannot be bounded before development landmark: {race_id}")
        ranks, unclassified = official_ranks(q_text)
        if set(frame.driver_number) != ranks.keys() | unclassified:
            raise ValueError(f"FIA qualifying roster differs from cached candidate roster: {race_id}")
        for row in frame.itertuples(index=False):
            n = row.driver_number
            if (n in ranks and row.qualifying_position != ranks[n]) or (
                    n in unclassified and pd.notna(row.qualifying_position)):
                raise ValueError(f"FIA rank disagrees with cached feature: {race_id} car {n}")
        result_positions = classification(result_text)
        official_podium = [next(iter(result_positions[i])) for i in (1, 2, 3)
                           if len(result_positions.get(i, ())) == 1]
        if len(set(official_podium)) != 3 or set(official_podium) != set(frame.loc[frame[TARGET].eq(1), "driver_number"]):
            raise ValueError(f"FIA final podium disagrees with cached labels: {race_id}")
        anchors[race_id] = {"fia_qualifying": q_src, "fia_final_race": result_src,
                            "archive_display": q.displayed_published_date + " " + q.displayed_timezone_token,
                            "conservative_publication_upper_bound_utc": bound.isoformat(),
                            "development_landmark_utc": landmark.isoformat(),
                            "final_result_archive_upper_bound_utc": publication_upper_bound(result).isoformat(),
                            "margin_before_landmark_minutes": (landmark - bound).total_seconds() / 60,
                            "unclassified_car_numbers": sorted(unclassified)}
    data["unclassified"] = data.qualifying_position.isna().astype(int)
    # Only classified rank and explicit classification absence reach the estimator.
    # Zero is a missing-rank encoding in this development model, never a position.
    data["qualifying_position"] = data.qualifying_position.fillna(0)
    return data.drop(columns="_merge"), race_times, anchors, sha256(handoff_path)


def chronological_parts(race_times):
    order = sorted(race_times, key=race_times.__getitem__)
    if len(order) < 10 or len(set(race_times.values())) != len(order):
        raise ValueError("This diagnostic requires at least ten distinct ordered weekends")
    a, b = int(len(order) * .6), int(len(order) * .8)
    return {"train": order[:a], "validation": order[a:b], "test": order[b:]}


def evaluate(model, data, races, prior):
    data = data.copy()
    data["probability"] = model.predict_proba(data[MODEL_COLUMNS])[:, list(model.classes_).index(1)]
    details = []
    for race_id in races:
        race = data[data.race_id.eq(race_id)]
        actual = sorted(race.loc[race[TARGET].eq(1), "driver_number"])
        picks = race.sort_values(["probability", "driver_number"], ascending=[False, True]).head(3).driver_number.tolist()
        baseline = race.loc[race.unclassified.eq(0)].sort_values(
            ["qualifying_position", "driver_number"]).head(3).driver_number.tolist()
        if len(baseline) != 3:
            raise ValueError(f"Qualifying top-three baseline unavailable: {race_id}")
        details.append(dict(race_id=race_id, actual=actual, rf_picks=picks, baseline_picks=baseline,
                            rf_hits=len(set(picks) & set(actual)), baseline_hits=len(set(baseline) & set(actual))))
    counts = pd.DataFrame(details)
    p = data["probability"]
    return dict(weekends=len(races), rows=len(data),
                rf_mean_hits=float(counts.rf_hits.mean()), baseline_mean_hits=float(counts.baseline_hits.mean()),
                rf_exact_sets=int(counts.rf_hits.eq(3).sum()), baseline_exact_sets=int(counts.baseline_hits.eq(3).sum()),
                rf_average_precision=float(average_precision_score(data[TARGET], p)),
                rf_brier=float(brier_score_loss(data[TARGET], p)),
                constant_training_prior=float(prior),
                constant_prior_brier=float(brier_score_loss(data[TARGET], [prior] * len(data))),
                per_race=details)


def run(root, cache, output_dir=None):
    data, times, anchors, handoff_digest = evidence_rows(root, cache)
    parts = chronological_parts(times)
    train, validation, test = (data[data.race_id.isin(races)] for races in parts.values())
    for history, next_partition in ((parts["train"], parts["validation"]),
                                    (parts["train"] + parts["validation"], parts["test"])):
        latest_training_label = max(utc(anchors[race]["final_result_archive_upper_bound_utc"],
                                        "final result archive bound") for race in history)
        first_prediction = min(utc(anchors[race]["development_landmark_utc"],
                                   "development landmark") for race in next_partition)
        if latest_training_label >= first_prediction:
            raise ValueError("Training result archives do not predate this evaluation partition")
    model = RandomForestClassifier(**FOREST_PARAMETERS)
    model.fit(train[MODEL_COLUMNS], train[TARGET])
    validation_metrics = evaluate(model, validation, parts["validation"], train[TARGET].mean())
    development = pd.concat([train, validation], ignore_index=True)
    model.fit(development[MODEL_COLUMNS], development[TARGET])
    report = dict(status="DEVELOPMENT ONLY - UNVERIFIED - METRICS ONLY",
                scope="Retrospective after final FIA qualifying, using qualifying classification roster",
                production_approved=False, model_features=MODEL_COLUMNS, forest_parameters=FOREST_PARAMETERS,
                software_versions=versions(), draft_handoff_sha256=handoff_digest,
                rows=len(data), partitions=parts, evidence=anchors,
                validation=validation_metrics, test=evaluate(model, test, parts["test"], development[TARGET].mean()))
    if output_dir is not None:
        _export_experimental_package(development_output_path(output_dir), model, data, parts, report)
    return report


def _export_experimental_package(output_dir, model, data, partitions, report):
    """Persist the same metrics-only experiment in a distinct dev-only namespace."""
    output_dir = Path(output_dir).resolve()
    output_dir.mkdir(parents=True, exist_ok=True)
    features_path = output_dir / "replay_features.csv"
    labels_path = output_dir / "replay_labels.csv"
    evaluation_path = output_dir / "evaluation.json"
    model_path = output_dir / "qualifying_rank_rf.joblib"
    metadata_path = output_dir / "metadata.json"

    replay_features = data[["race_id", "driver_number", "qualifying_position", "unclassified"]].copy()
    replay_features["driver_number"] = replay_features.driver_number.astype(int)
    replay_features["qualifying_position"] = replay_features.qualifying_position.astype(int)
    replay_features["unclassified"] = replay_features.unclassified.astype(int)
    replay_labels = data[["race_id", "driver_number", TARGET]].copy()
    replay_labels["driver_number"] = replay_labels.driver_number.astype(int)
    replay_labels[TARGET] = replay_labels[TARGET].astype(int)
    replay_features.to_csv(features_path, index=False, lineterminator="\n")
    replay_labels.to_csv(labels_path, index=False, lineterminator="\n")
    evaluation_path.write_text(json.dumps(report, indent=2, allow_nan=False), encoding="utf-8")
    joblib.dump(model, model_path, compress=3)

    # Verify a fresh deserialization on the untouched test races before publishing metadata.
    loaded = joblib.load(model_path)
    test = data[data.race_id.isin(partitions["test"])].copy()
    expected = model.predict_proba(test[MODEL_COLUMNS])
    actual = loaded.predict_proba(test[MODEL_COLUMNS])
    np.testing.assert_allclose(actual, expected, rtol=0, atol=0)
    test_rows = test[["race_id", "driver_number", TARGET]].copy()
    test_rows["podium_probability"] = actual[:, list(loaded.classes_).index(1)]
    test_rows["predicted_pick"] = False
    for _, indices in test_rows.groupby("race_id").groups.items():
        chosen = test_rows.loc[indices].sort_values(
            ["podium_probability", "driver_number"], ascending=[False, True]
        ).head(3).index
        test_rows.loc[chosen, "predicted_pick"] = True
    test_rows.to_csv(output_dir / "heldout_predictions.csv", index=False, lineterminator="\n")

    # The persisted held-out report must reproduce the original evaluator's picks.
    for race_id, details in {item["race_id"]: item for item in report["test"]["per_race"]}.items():
        replay = test_rows.loc[test_rows.race_id.eq(race_id)]
        picks = replay.loc[replay.predicted_pick, "driver_number"].astype(int).tolist()
        actual = replay.loc[replay[TARGET].eq(1), "driver_number"].astype(int).tolist()
        if set(picks) != set(details["rf_picks"]) or set(actual) != set(details["actual"]):
            raise ValueError(f"Saved artifact predictions disagree with original held-out evaluator: {race_id}")

    from podium_handoff import sha256
    files = {
        "replay_features.csv": sha256(features_path),
        "replay_labels.csv": sha256(labels_path),
        "evaluation.json": sha256(evaluation_path),
        "qualifying_rank_rf.joblib": sha256(model_path),
        "heldout_predictions.csv": sha256(output_dir / "heldout_predictions.csv"),
    }
    metadata = {
        "artifact_type": "EXPERIMENTAL_DEVELOPMENT_ONLY",
        "production_approved": False,
        "contract_version": "development-only",
        "task": "podium_retrospective_qualifying_rank",
        "model_name": "random_forest",
        "model_version": "development-qualifying-rank-rf-" + files["qualifying_rank_rf.joblib"][:16],
        "features": MODEL_COLUMNS,
        "forbidden_inputs": [TARGET, "grid_position", "starting_grid", "finishing_position", "race_result"],
        "forest_parameters": FOREST_PARAMETERS,
        "train_races": partitions["train"],
        "validation_races": partitions["validation"],
        "test_races": partitions["test"],
        "fit_scope": "train plus validation; test weekends excluded from fitting and tuning",
        "preprocessing": "No fitted preprocessing; qualifying rank is numeric and unclassified is an explicit binary indicator",
        "source_handoff_sha256": report["draft_handoff_sha256"],
        "source_evidence": report["evidence"],
        "files": files,
        "reload_parity_test_rows": len(test),
        "reload_parity_verified": True,
        "limitations": [
            "Not production approved and not Contract v2 trained.",
            "Retrospective historical replay only; not a live or future-race forecast.",
            "Uses official final qualifying classification and omits feature publication/roster attestations.",
            "Only qualifying_position and explicit unclassified indicator are model features.",
            "No probability calibration or claim of superiority over qualifying top three.",
        ],
    }
    metadata_path.write_text(json.dumps(metadata, indent=2, allow_nan=False), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--development-only", action="store_true", required=True)
    parser.add_argument("--packets", type=Path, required=True)
    parser.add_argument("--fia-cache", type=Path, required=True)
    parser.add_argument("--output-dir", type=Path,
                        help="Optional dedicated development-only artifact directory; never a production artifact path")
    args = parser.parse_args()
    print(json.dumps(run(args.packets, args.fia_cache, args.output_dir), indent=2, allow_nan=False))
