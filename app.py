"""Run with the project interpreter: python -m streamlit run app.py."""
import json
from dataclasses import asdict
from datetime import datetime, timezone
import streamlit as st
from f1_dashboard import archive, demo, predictions
from f1_dashboard import real_models
from f1_dashboard import development_inference
from f1_dashboard.contracts import matched_picks, readiness, utc

st.set_page_config(page_title="Apex | F1 Analytics", page_icon="🏎️", layout="wide")


def picks_cards(picks, names):
    for column, code in zip(st.columns(3), sorted(picks, key=lambda code: names[code])):
        with column.container(border=True):
            st.caption("PODIUM PICK · UNORDERED")
            st.subheader(names[code])
            st.caption(code)


with st.sidebar:
    st.title("APEX / F1")
    st.caption("AI2002 · Race prediction & analytics")
    page = st.radio("Workspace", ["Podium forecast", "Forecast archive", "Lap-time estimator",
                                  "Experimental historical replay"], key="page")
    st.divider()
    st.warning("DEMO MODE")
    st.caption("The existing forecast, archive, and lap-estimator pages use synthetic inputs and illustrative demo predictions.")
    st.caption("A separate DEVELOPMENT/EXPERIMENTAL page runs a limited historical qualifying-rank Random Forest.")
    st.caption("No approved production model or live race-data feed is connected.")
    st.caption("M1 · Shayan / Streamlit & integration")

st.caption("AI2002  /  FORMULA 1 ANALYTICS")

if page == "Podium forecast":
    st.title("The next podium.")
    st.write("Three drivers to watch. Any finishing order.")
    st.info("Real calendar entries · demo readiness, inputs and outputs. Scenarios do not report live race status.")
    races = demo.upcoming_races()
    if not races:
        st.warning("No upcoming races remain in the demo calendar. Ask M2 for an updated calendar snapshot.")
        st.caption(f"Static calendar checked {demo.CALENDAR_CHECKED}.")
        st.stop()
    race_id = st.selectbox("Upcoming Grand Prix", [r.race_id for r in races],
                           format_func=lambda value: next(f"{r.name} · {r.local_date}" for r in races if r.race_id == value),
                           key="race")
    race = next(r for r in races if r.race_id == race_id)
    st.caption(f"{race.circuit} · {race.local_date} (venue-local date) · Start {race.start_utc} (UTC)")
    scenario = st.selectbox("Demo readiness scenario", demo.SCENARIOS, key="scenario")
    real_stage = "post_grid" if scenario == "Official grid ready" else "post_qualifying"
    real_status = real_models.podium_status(real_stage)
    if real_status["available"]:
        st.info(f"Approved M3 {real_stage} artifact is installed ({real_status['model_version']}); a reviewed live context is still required. This screen is running demo predictions.")
    else:
        st.warning(f"Real {real_stage} inference unavailable: {real_status['reason']}. The forecast below remains explicitly demo-only.")
    practice = st.checkbox("Include available demo practice pace", value=True, key="practice")
    inputs = demo.load_demo_inputs(race, scenario, practice)
    state = readiness(inputs)
    ready = state.startswith("Ready")
    (st.success if ready else st.warning)(state)
    cols = st.columns(4)
    for col, label, available in zip(cols, ["Qualifying", "Practice (optional)", "Qualifying weather", "Official grid"],
                                    [inputs.qualifying_available_utc, inputs.practice_available_utc,
                                     inputs.weather_available_utc, inputs.grid_available_utc]):
        col.metric(label, "Available (demo)" if available else "Missing")
    include_grid = scenario == "Official grid ready"
    st.caption("Grid-ready generates an updated forecast; previously saved qualifying forecasts stay unchanged.")
    with st.expander("Inspect demo inputs and forecast cutoff"):
        st.json(asdict(inputs))
        st.caption(f"Static calendar checked {demo.CALENDAR_CHECKED}. Source: {demo.CALENDAR_SOURCE}")
    selection = (race_id, scenario, practice)
    if st.session_state.get("forecast_selection") != selection:
        st.session_state.pop("forecast", None)
        st.session_state["forecast_selection"] = selection
    if st.button("Generate demo forecast", disabled=not ready, type="primary", key="generate"):
        try:
            picks = predictions.predict_podium(inputs, include_grid)
            st.session_state["forecast"] = archive.make_snapshot(inputs, picks, include_grid)
        except ValueError as error:
            st.error(str(error))
    forecast = st.session_state.get("forecast")
    if forecast:
        st.subheader("Demo podium picks")
        picks_cards(forecast["picks"], forecast["driver_names"])
        st.caption("Alphabetical display · no predicted P1/P2/P3 · no calibrated probabilities.")
        st.caption(f"{forecast['mode']} · {forecast['model_version']} · Cutoff {forecast['cutoff_utc']}")
        st.caption(f"Created {forecast['created_at_utc']}")
        if st.button("Save demo forecast to archive", key="save"):
            try:
                if datetime.now(timezone.utc) >= utc(forecast["race"]["start_utc"]):
                    raise ValueError("Race has started; this snapshot can no longer be saved as pre-race.")
                if st.session_state.get("saved_id") == forecast["forecast_id"]:
                    st.info("This forecast is already saved.")
                else:
                    archive.save_snapshot(forecast)
                    st.session_state["saved_id"] = forecast["forecast_id"]
                    st.success("Saved locally. Open Forecast archive to review or download it.")
            except (OSError, ValueError) as error:
                st.error(f"Could not save forecast: {error}")

elif page == "Forecast archive":
    st.title("Before the lights went out.")
    st.write("Preserved forecast snapshots, compared by driver overlap.")
    st.info("DEMO archive · the Sample Grand Prix and its actual podium are fictional. New saves await a matching result.")
    try:
        records, errors = archive.load_snapshots()
    except OSError as error:
        records, errors = [], [f"Could not read local archive: {error}"]
    for error in errors:
        st.warning(error)
    records = sorted([demo.SAMPLE_FORECAST, *records], key=lambda item: item["created_at_utc"], reverse=True)
    selected = st.selectbox("Saved forecast", range(len(records)),
                            format_func=lambda i: f"{records[i]['race']['name']} · {records[i]['mode']} · {records[i]['created_at_utc']} · {records[i]['forecast_id'][:8]}",
                            key="archive_record")
    record = records[selected]
    st.subheader(record["race"]["name"])
    picks_cards(record["picks"], record["driver_names"])
    st.caption(f"Mode: {record['mode']} · Model: {record['model_version']}")
    st.caption(f"Created {record['created_at_utc']} · Input cutoff {record['cutoff_utc']}")
    result = demo.DEMO_RESULTS.get(record["race"]["race_id"])
    if result:
        st.metric("Podium picks matched (any order)", f"{matched_picks(record['picks'], result['podium'])} / 3")
        st.write("Actual podium — fictional demo result")
        st.write(" · ".join(f"P{position}: {code}" for position, code in enumerate(result["podium"], start=1)))
        st.caption(f"{result['source']} · Available {result['available_at_utc']}")
    else:
        st.info("Awaiting official race result. This demo does not fetch results.")
    st.download_button("Download saved forecast JSON", json.dumps(record, indent=2),
                       file_name=f"{record['forecast_id']}.json", mime="application/json")
    with st.expander("Saved input snapshot"):
        st.json(record["input_snapshot"])

elif page == "Lap-time estimator":
    st.title("Find your lap time.")
    st.write("Estimate a clean lap from four inputs.")
    lap_status = real_models.lap_status()
    if lap_status["available"]:
        st.info(f"Approved M3 lap artifact is installed ({lap_status['model_version']}); a reviewed lap context is still required. The estimator below remains demo-only.")
    else:
        st.warning(f"Real lap inference unavailable: {lap_status['reason']}. The estimator below remains explicitly demo-only.")
    st.info("DEMO formula · separate from the podium forecast · supported ranges are demo limits, not training coverage.")
    with st.form("lap_form"):
        left, right = st.columns(2)
        with left:
            circuit = st.selectbox("Circuit", list(predictions.CIRCUIT_BASE_SECONDS), key="lap_circuit")
            compound = st.selectbox("Tire compound", list(predictions.COMPOUND_PENALTY), key="compound")
        with right:
            age = st.number_input("Tire age (laps)", min_value=0, max_value=60, value=5, step=1, key="age")
            temp = st.number_input("Track temperature (°C)", min_value=10.0, max_value=65.0, value=35.0, step=0.5, key="temp")
        submitted = st.form_submit_button("Estimate demo lap time", type="primary")
    if submitted:
        try:
            estimate = predictions.estimate_lap(circuit, compound, age, temp)
            st.metric("Estimated clean lap time (demo)", f"{estimate.seconds:.3f} s")
            st.caption(f"Inputs: {circuit} · {compound} · {age} laps · {temp:g} °C")
            if estimate.test_mae_seconds is None:
                st.write("Typical test error: unavailable — awaiting M3's held-out evaluation.")
            else:
                st.write(f"Typical test error (MAE): {estimate.test_mae_seconds:.3f} s")
            st.caption(f"Model: {estimate.model_version}. Illustrative estimate; not a race or qualifying prediction.")
        except ValueError as error:
            st.error(str(error))

else:
    st.title("Historical podium model replay")
    st.warning("Experimental model trained on historical FIA race results; not production-verified.")
    st.caption("Retrospective experiment only. It is not a live forecast, an approved Contract v2 model, or evidence of performance superiority.")
    try:
        experiment = development_inference.load_experiment()
    except development_inference.DevelopmentArtifactError as error:
        st.error(str(error))
        st.code("cd D:\\AI_Project\\AI-Project\\modelling\n"
                ".\\.venv\\Scripts\\python.exe development_podium.py --development-only "
                "--packets data\\handoffs_2024 --fia-cache $env:TEMP\\ai2002-fia-2024-index "
                "--output-dir artifacts\\development\\podium_2024_qualifying", language="powershell")
    else:
        metadata = experiment["metadata"]
        test = experiment["evaluation"]["test"]
        st.caption(f"Model {metadata['model_version']} · features: {', '.join(metadata['features'])} · "
                   f"fit races: {len(metadata['train_races']) + len(metadata['validation_races'])} · "
                   f"held-out races: {len(metadata['test_races'])}")
        metric_cols = st.columns(4)
        metric_cols[0].metric("Held-out RF hits / race", f"{test['rf_mean_hits']:.2f} / 3")
        metric_cols[1].metric("Qualifying top-three baseline", f"{test['baseline_mean_hits']:.2f} / 3")
        metric_cols[2].metric("Held-out average precision", f"{test['rf_average_precision']:.3f}")
        metric_cols[3].metric("Held-out Brier score", f"{test['rf_brier']:.3f}")
        st.caption("Chronological split: 7 train / 2 validation / 3 test weekends. Test metrics are held out; validation selects no new parameters.")
        mode = st.radio("Prediction input", ["Historical 2024 race", "Enter qualifying order"],
                        horizontal=True, key="experimental_input_mode")
        if mode == "Historical 2024 race":
            test_races = metadata["test_races"]
            all_races = metadata["train_races"] + metadata["validation_races"] + test_races
            race_id = st.selectbox("2024 Grand Prix", all_races,
                                   format_func=lambda value: value.removeprefix("2024_").replace("_gp", "").replace("_", " ").title(),
                                   key="experimental_race")
            if st.button("Run experimental historical prediction", key="run_experimental_replay"):
                try:
                    replay = development_inference.historical_race(experiment, race_id)
                    st.session_state["experimental_replay"] = replay
                except (ValueError, development_inference.DevelopmentArtifactError) as error:
                    st.error(str(error))
            replay = st.session_state.get("experimental_replay")
            if replay and replay["race_id"] == race_id:
                status = "HELD-OUT TEST" if replay["split"] == "test" else f"NON-HELD-OUT ({replay['split'].upper()}; used in final fit)"
                st.info(f"{race_id} · {status}")
                st.dataframe(replay["predictions"], hide_index=True, width="stretch")
                if replay["split"] == "test":
                    hits = len(set(replay["predictions"].loc[replay["predictions"].is_podium_pick, "driver_number"])
                               & set(replay["actual_podium_driver_numbers"]))
                    baseline_hits = len(set(replay["baseline_driver_numbers"]) & set(replay["actual_podium_driver_numbers"]))
                    st.metric("Held-out picks matching actual podium", f"{hits} / 3", delta=f"qualifying baseline: {baseline_hits} / 3")
                else:
                    st.caption("The model was fitted using this race; this replay is not held-out evaluation.")
                with st.expander("Post-prediction comparison (actual result is not a model input)"):
                    st.write({"actual_podium_driver_numbers": replay["actual_podium_driver_numbers"],
                              "qualifying_baseline_driver_numbers": replay["baseline_driver_numbers"]})
        else:
            with st.form("experimental_custom_order_form"):
                ranks_csv = st.text_area("Qualifying order CSV",
                    value="driver_number,driver_name,qualifying_position\n",
                    help="Use unique driver numbers/names and positive integer qualifying positions. Leave position blank only for an explicitly unclassified driver.",
                    key="experimental_ranks_csv")
                submitted = st.form_submit_button("Run experimental prediction", key="run_experimental_custom")
            if submitted:
                try:
                    drivers = development_inference.validate_custom_order(ranks_csv)
                    result = development_inference.predict(experiment["model"], drivers)
                    st.session_state["experimental_custom_result"] = result
                except (ValueError, development_inference.DevelopmentArtifactError) as error:
                    st.error(str(error))
            result = st.session_state.get("experimental_custom_result")
            if result is not None:
                st.caption("User-supplied qualifying order · no race result was supplied to the model.")
                st.dataframe(result, hide_index=True, width="stretch")
        st.caption("Limitations: this small historical experiment uses only qualifying position plus an explicit unclassified indicator. "
                   "Historical final classifications establish rank evidence but do not establish the Contract v2 cutoff/roster availability attestation. "
                   "Predicted probabilities are uncalibrated research outputs.")

st.divider()
st.caption("APEX / AI2002 · Student prototype · Demo inputs and outputs")
