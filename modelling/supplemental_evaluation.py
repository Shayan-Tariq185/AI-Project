"""Supplementary evaluation on frozen predictions; no selection on the test set."""
from collections import Counter
import numpy as np
from scipy.stats import binomtest

from modelling.lap_support import lap_rejection_reasons


def joint_lap_support(train):
    support = {}
    for (circuit, compound, age), rows in train.groupby(["circuit", "compound", "tyre_age_laps"]):
        temps = rows.track_temperature_c
        support.setdefault(circuit, {}).setdefault(compound, {})[str(int(age))] = {
            "min": float(temps.min()), "max": float(temps.max()), "n": len(temps),
        }
    return support


def _errors(rows, column):
    if rows.empty:
        return None
    residual = rows[column] - rows.duration_s
    return {"mae": float(residual.abs().mean()), "rmse": float(np.sqrt((residual ** 2).mean())),
            "bias": float(residual.mean())}


def _lap_summary(rows):
    accepted = rows.loc[rows.reasons.map(len).eq(0)]
    columns = {"lr": "prediction_s", "circuit_mean": "train_circuit_mean_s",
               "global_mean": "train_global_mean_s"}
    return {
        "total": len(rows), "accepted": len(accepted), "rejected": len(rows) - len(accepted),
        "reasons": dict(Counter(reason for reasons in rows.reasons for reason in reasons)),
        "all_repeat_circuit": {key: _errors(rows, column) for key, column in columns.items()},
        "accepted_only": {key: _errors(accepted, column) for key, column in columns.items()},
    }


def evaluate_lap_support(rows, support, *, joint=None):
    rows = rows.loc[rows.prediction_s.notna()].copy()
    rows["reasons"] = [
        lap_rejection_reasons(support, r.circuit, r.compound, r.tyre_age_laps,
                              r.track_temperature_c, joint=joint) for r in rows.itertuples()
    ]
    rows["temperature_band"] = rows.track_temperature_c.map(lambda t: int(t // 5) * 5)
    rows["age_band"] = rows.tyre_age_laps.map(lambda age: int(age // 5) * 5)
    groups = {"by_circuit": "circuit", "by_compound": "compound",
              "by_temperature_5c_lower_inclusive": "temperature_band",
              "by_age_5lap_lower_inclusive": "age_band"}
    return {**_lap_summary(rows), **{
        label: {str(key): _lap_summary(group) for key, group in rows.groupby(field)}
        for label, field in groups.items()
    }}


def rf_comparison(rows, result):
    """Pair by weekend and resample whole weekends with a fixed seed."""
    columns = [key for key, metrics in result.items() if "per_race_correct" in metrics]
    races = {}
    for race_id, group in rows.groupby("race_id"):
        ids = lambda selected: sorted(int(n) for n in group.loc[selected, "driver_number"])
        names = dict(zip(group.driver_number.astype(int), group.driver_name, strict=True))
        races[race_id] = {"actual": ids(group.podium.eq(1)), "driver_names": names,
                          **{key: {"picks": ids(group[f"{key}_pick"]),
                                   "hits": result[key]["per_race_correct"][race_id]} for key in columns}}
    uncertainty = {}
    for key in columns[1:]:
        delta = np.array([race["rich_rf"]["hits"] - race[key]["hits"] for race in races.values()])
        rng = np.random.default_rng(42)
        samples = rng.choice(delta, (10000, len(delta)), replace=True).mean(axis=1)
        wins, losses = int((delta > 0).sum()), int((delta < 0).sum())
        uncertainty[key] = {"delta_hits_per_race": float(delta.mean()), "wins": wins,
                            "losses": losses, "ties": int((delta == 0).sum()),
                            "race_bootstrap_95": np.quantile(samples, [.025, .975]).tolist(),
                            "paired_sign_p": float(binomtest(wins, wins + losses).pvalue) if wins + losses else 1.0}
    return {"per_race": races, "paired_race_comparisons": uncertainty}
