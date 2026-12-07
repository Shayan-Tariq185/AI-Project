"""Interactive inference for independent academic artifact packages."""
import json

import pandas as pd
from streamlit.errors import StreamlitAPIException

from f1_dashboard import ui
from f1_dashboard.academic_inputs import podium_inputs
from modelling.historical_data import LAP_FEATURES, RF_FEATURES
from modelling.historical_experiments import OUTPUT, load_artifact
from modelling.lap_support import lap_rejection_reasons


STAGES = {"Post-qualifying": "post_qualifying", "Post-grid": "post_grid"}
REBUILD = ".venv\\Scripts\\python.exe -m modelling.historical_experiments"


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
        run = st.form_submit_button("Predict podium", type="primary")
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
            if not inference.reset_index(drop=True).equals(
                    podium_inputs(rows, stage).reset_index(drop=True)):
                st.caption("Counterfactual edits compared with the original archived outcome.")
            st.write(f"Matches against archived actual podium · {len(actual & set(picks.driver_number))} / 3")
            st.dataframe(ranking.assign(archived_podium=ranking.driver_number.isin(actual)), hide_index=True)


def lap_input(support, circuit, compound, age, temperature, *, joint=None):
    reasons = lap_rejection_reasons(support, circuit, compound, age, temperature, joint=joint)
    if reasons:
        raise ValueError("Choose inputs covered in training: " + ", ".join(reasons))
    return pd.DataFrame([[circuit, compound, age, temperature]], columns=LAP_FEATURES)


def _render_lap(st):
    model, metadata = load_artifact(OUTPUT, "lap")
    root = OUTPUT / "lap"
    sidecars = {"joint_support.json", "supplemental_evaluation.json"}
    if not sidecars <= metadata["hashes"].keys():
        raise ValueError("Rebuild the academic packages to enable audited joint lap support.")
    joint = json.loads((root / "joint_support.json").read_text(encoding="utf-8"))
    cohort = json.loads((root / "supplemental_evaluation.json").read_text(encoding="utf-8"))["test"]["joint_ui"]
    support = metadata["training_support"]
    circuit = st.selectbox("Circuit covered in training", sorted(joint), key="historical_circuit")
    st.caption("Dry, clean practice flying laps. Tyre age includes prior use of the set. "
               "Temperature bounds come from training laps with the same circuit, compound and age.")
    compound = st.selectbox("Tyre compound", sorted(joint[circuit]), key="historical_compound")
    ages = joint[circuit][compound]
    age = st.number_input("Tyre age at lap start", min_value=min(map(int, ages)),
                          max_value=max(map(int, ages)), key=f"age_{circuit}")
    bounds = ages.get(str(age))
    if bounds is None:
        st.warning("This tyre age was unobserved for the chosen circuit and compound.")
        return
    st.caption(f"Temperature support for this combination comes from {bounds['n']} training laps.")
    with st.form(f"historical_lap_{circuit}"):
        low, high = bounds["min"], bounds["max"]
        temperature = st.number_input("Track temperature (°C)", min_value=low, max_value=high,
                                      value=(low + high) / 2, step=0.1, disabled=low == high,
                                      key=f"temp_{circuit}_{compound}_{age}")
        run = st.form_submit_button("Predict lap time", type="primary")
    if run:
        inputs = lap_input(support, circuit, compound, age, temperature, joint=joint)
        seconds = float(model.predict(inputs)[0])
        minutes, millis = divmod(round(seconds * 1000), 60000)
        st.metric("Predicted practice lap", f"{seconds:.3f} s")
        st.write(f"`{minutes:02d}:{millis / 1000:06.3f}`")
    test = metadata["metrics"]["test"]
    full = test["supported_circuit_lr"]
    st.caption(f"All repeat-circuit test laps · {full['n']} laps · LR MAE {full['mae']:.2f} s, "
               f"circuit mean {test['supported_train_circuit_mean']['mae']:.2f} s. "
               f"90% of observed errors were at most {test['absolute_error_p90_s']:.2f} s for LR.")
    if cohort["accepted"]:
        scores = cohort["accepted_only"]
        st.caption(f"UI-supported test subset · {cohort['accepted']} / {cohort['total']} laps ({cohort['rejected']} outside support) · "
                   f"LR MAE {scores['lr']['mae']:.2f} s, circuit mean {scores['circuit_mean']['mae']:.2f} s. "
                   "These cohort errors do not give an individual prediction interval.")


def render(st, stage):
    if stage == "lap":
        ui.hero("02 / LAP-TIME PREDICTION", "Practice lap time.", "Dry flying laps.",
                "Historical Linear Regression with circuit, compound, tyre age and track temperature.")
        render_page = _render_lap
    else:
        ui.hero("01 / PODIUM PREDICTION", "Historical podium.", "Two pre-race stages.",
                "Run a fitted Random Forest on qualifying, practice and weather, with official grid inputs at the later stage.")
        render_page = _render_podium
    st.caption("Saved academic model · historical evaluation. Archived publication timing remains unverified; "
               "this replay is not evidence of a forecast saved before the original race.")
    try:
        render_page(st)
    except (OSError, ValueError, KeyError, TypeError, StreamlitAPIException) as error:
        st.error(f"Model inference unavailable · {error}")
        st.code(REBUILD, language="powershell")
