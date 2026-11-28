"""Opt-in bridge to approved M3 artifacts; never supplies demo fallbacks.

The dashboard's existing demo functions remain independent. This module checks
stage-specific artifact availability and exposes the reviewed M3 adapter for a
future evidence-backed context provider.
"""
from pathlib import Path
import sys

_REPOSITORY = Path(__file__).resolve().parents[1]
_MODELLING = _REPOSITORY / "modelling"
if str(_MODELLING) not in sys.path:
    sys.path.insert(0, str(_MODELLING))

import m3
import lap_model
import integration_adapter


def podium_status(stage: str) -> dict:
    if stage not in m3.STAGES:
        raise ValueError(f"Unsupported podium stage: {stage}")
    path = m3.ARTIFACTS / f"{stage}.joblib"
    if not path.is_file():
        return {"available": False, "stage": stage, "reason": "approved_artifact_missing"}
    try:
        metadata = m3._metadata(path, stage)
        m3._load_model(path, stage)
    except (OSError, ValueError) as exc:
        return {"available": False, "stage": stage,
                "reason": "artifact_incompatible", "detail": str(exc)}
    return {"available": True, "stage": stage,
            "model_version": metadata["model_version"],
            "context_required": True}


def lap_status() -> dict:
    path = lap_model.ARTIFACTS / "linear_regression.joblib"
    if not path.is_file():
        return {"available": False, "reason": "approved_artifact_missing"}
    try:
        metadata = lap_model._metadata(path)
        lap_model._load(path, metadata)
    except (OSError, ValueError) as exc:
        return {"available": False, "reason": "artifact_incompatible", "detail": str(exc)}
    return {"available": True, "model_version": metadata["model_version"],
            "context_required": True}


def predict_podium(inputs, include_grid=False, *, context):
    """Run the production M3 adapter; missing evidence/artifacts fail closed."""
    return integration_adapter.predict_podium(inputs, include_grid, context=context)


def estimate_lap(circuit, compound, tire_age_laps, track_temp_c, *, context):
    """Run the production M3 adapter; missing evidence/artifacts fail closed."""
    return integration_adapter.estimate_lap(
        circuit, compound, tire_age_laps, track_temp_c, context=context)
