"""Interactive inference for independent academic artifact packages."""
import math

import pandas as pd
from streamlit.errors import StreamlitAPIException

from f1_dashboard import ui
from modelling.historical_data import LAP_FEATURES, RF_FEATURES
from modelling.historical_experiments import OUTPUT, load_artifact


STAGES = {"Post-qualifying": "post_qualifying", "Post-grid": "post_grid"}
REBUILD = ".venv\\Scripts\\python.exe -m modelling.historical_experiments"


def podium_inputs(rows, stage):
    features = RF_FEATURES[stage]
    numbers = rows.driver_number
    if not 18 <= len(rows) <= 22 or numbers.duplicated().any() or not numbers.between(1, 99).all():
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


def _render_podium(st):
    stage = STAGES[st.selectbox("Prediction stage", list(STAGES), key="historical_stage")]
    model, metadata = load_artifact(OUTPUT, stage)
    root = OUTPUT / stage
    table = pd.read_csv(root / "inputs.csv")
    races = {race: split for split in ("test", "validation", "train") for race in metadata["groups"][split]}
    race = st.selectbox("Historical race", list(races), key="historical_race")
    st.caption(f"Evaluation split · {races[race]}. Edit the archived pre-race inputs to explore a scenario.")
    rows = table.loc[table.race_id.eq(race)].set_index("driver_number", drop=False)
    weather_fields = [f for f in RF_FEATURES[stage] if "temp_c" in f or "rainfall" in f]
    fields = ["driver_number", "driver_name", *[f for f in RF_FEATURES[stage] if f not in weather_fields]]
    st.caption("Pace gaps are in seconds. Leave unavailable pace or weather blank. Rainfall uses 0 for dry and 1 for rain observed.")
    with st.form(f"historical_podium_{stage}_{race}"):
        drivers = st.data_editor(rows[fields], hide_index=True, disabled=["driver_number", "driver_name"],
                                 key=f"drivers_{stage}_{race}")
        weather = st.data_editor(rows[weather_fields].iloc[:1], hide_index=True,
                                 key=f"weather_{stage}_{race}")
        run = st.form_submit_button("Predict experimental podium", type="primary")
    if run:
        combined = drivers.assign(**weather.iloc[0].to_dict())
        inference = podium_inputs(combined, stage)
        ranking = drivers[["driver_number", "driver_name"]].reset_index(drop=True)
        ranking["model_score"] = model.predict_proba(inference)[:, 1]
        picks = ranking.sort_values(["model_score", "driver_number"], ascending=[False, True]).head(3)
        ui.picks_cards(picks.driver_number.astype(str).tolist(),
                       dict(zip(picks.driver_number.astype(str), picks.driver_name, strict=True)),
                       experimental=True)
        st.caption("Three unordered picks. Random Forest scores are uncalibrated.")
        with st.expander("Driver scores and archived actual podium"):
            labels = pd.read_csv(root / "labels.csv")
            actual = set(labels.loc[labels.race_id.eq(race) & labels.podium.eq(1), "driver_number"])
            st.write(f"Matches against archived actual podium · {len(actual & set(picks.driver_number))} / 3")
            st.dataframe(ranking.assign(archived_podium=ranking.driver_number.isin(actual)), hide_index=True)


def lap_input(support, circuit, compound, age, temperature):
    details = support.get(circuit)
    if details is None or compound not in details["compounds"]:
        raise ValueError("Choose a circuit and compound covered in training.")
    if (not math.isfinite(age) or age % 1 or not details["age_min"] <= age <= details["age_max"]
            or not math.isfinite(temperature) or not details["temp_min"] <= temperature <= details["temp_max"]):
        raise ValueError("Tyre age and temperature must be inside the observed circuit ranges.")
    return pd.DataFrame([[circuit, compound, age, temperature]], columns=LAP_FEATURES)


def _render_lap(st):
    model, metadata = load_artifact(OUTPUT, "lap")
    support = metadata["training_support"]
    circuit = st.selectbox("Circuit covered in training", sorted(support), key="historical_circuit")
    ranges = support[circuit]
    st.caption("Dry, clean practice flying laps. Track temperature is in °C. Tyre age includes prior use of the set.")
    with st.form(f"historical_lap_{circuit}"):
        compound = st.selectbox("Tyre compound", ranges["compounds"], key="historical_compound")
        age = st.number_input("Tyre age at lap start", min_value=int(ranges["age_min"]),
                              max_value=int(ranges["age_max"]), key=f"age_{circuit}")
        temperature = st.number_input("Track temperature (°C)", min_value=float(ranges["temp_min"]),
                                      max_value=float(ranges["temp_max"]),
                                      value=(ranges["temp_min"] + ranges["temp_max"]) / 2,
                                      step=0.1, key=f"temp_{circuit}")
        run = st.form_submit_button("Predict experimental lap time", type="primary")
    if run:
        inputs = lap_input(support, circuit, compound, age, temperature)
        seconds = float(model.predict(inputs)[0])
        minutes, millis = divmod(round(seconds * 1000), 60000)
        st.metric("Predicted practice lap", f"{seconds:.3f} s")
        st.write(f"`{minutes:02d}:{millis / 1000:06.3f}`")
        test = metadata["metrics"]["test"]
        circuit_result = test["by_circuit"].get(circuit)
        st.caption(f"Across repeat-circuit held-out laps, MAE was "
                   f"{test['supported_circuit_lr']['mae']:.2f} s and 90% of observed errors were at most "
                   f"{test['absolute_error_p90_s']:.2f} s. This is pooled error context.")
        if circuit_result:
            st.caption(f"{circuit} held-out MAE · {circuit_result['mae']:.2f} s across {circuit_result['n']} laps.")
        else:
            st.caption("Circuit-specific held-out error is unavailable for this selection.")


def render(st, stage):
    if stage == "lap":
        ui.hero("EXPERIMENTAL", "Practice lap time.", "Dry flying laps.",
                "Historical Linear Regression with circuit, compound, tyre age and track temperature.")
        render_page = _render_lap
    else:
        ui.hero("EXPERIMENTAL", "Historical podium.", "Two pre-race stages.",
                "Run a fitted Random Forest on qualifying, practice and weather, with official grid inputs at the later stage.")
        render_page = _render_podium
    st.warning("Academic development model. Retrospective source publication timing remains unverified.")
    try:
        render_page(st)
    except (OSError, ValueError, KeyError, TypeError, StreamlitAPIException) as error:
        st.error(f"Experimental inference unavailable · {error}")
        st.code(REBUILD, language="powershell")
