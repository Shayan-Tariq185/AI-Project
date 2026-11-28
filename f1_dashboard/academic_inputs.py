"""Shared podium feature validation for academic RF inference."""
import math

import pandas as pd

from modelling.historical_data import RF_FEATURES


def podium_inputs(rows, stage):
    features = RF_FEATURES[stage]
    numbers = rows.driver_number
    if not 18 <= len(rows) <= 22 or numbers.duplicated().any() or not (numbers.between(1, 999) & numbers.mod(1).eq(0)).all():
        raise ValueError("Provide a complete, unique supported entrant field.")
    result = rows[features].apply(pd.to_numeric, errors="raise").astype(float)
    for field in features:
        values = result[field].dropna()
        if not values.map(math.isfinite).all():
            raise ValueError(f"Use finite values for {field}.")
        if field.endswith("gap_seconds") and not values.between(0, 120).all():
            raise ValueError("Pace gaps must be between 0 and 120 seconds.")
        if field.endswith("temp_c") and not values.between(-10, 80).all():
            raise ValueError("Temperatures must be between −10 and 80 °C.")
        if field.endswith("rainfall") and not values.isin([0, 1]).all():
            raise ValueError("Rainfall is encoded as 0 or 1.")
    ranks = result.qualifying_position.dropna()
    if (len(ranks) < 3 or ranks.duplicated().any() or
            not (ranks.between(1, 22) & ranks.mod(1).eq(0)).all()):
        raise ValueError("Supply at least three distinct qualifying ranks from 1 to 22.")
    if (result.qualifying_position.isna() & result.qualifying_gap_seconds.notna()).any():
        raise ValueError("Leave qualifying gap empty for an unclassified entrant.")
    if stage == "post_grid":
        pit = result.pit_lane
        grid = result.grid_position
        slots = grid.dropna()
        if (not pit.isin([0, 1]).all() or not grid.isna().eq(pit.eq(1)).all() or slots.duplicated().any()
                or not (slots.between(1, 22) & slots.mod(1).eq(0)).all() or len(slots) < 3):
            raise ValueError("Supply unique grid positions from 1 to 22 for grid starters. Use pit_lane = 1 and a blank slot for pit-lane starters.")
    return result
