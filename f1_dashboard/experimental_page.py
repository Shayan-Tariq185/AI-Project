"""Streamlit rendering for the isolated historical development RF workspace."""
from pathlib import Path

from . import development_inference, ui


def render(st, *, show_hero: bool = True) -> None:
    if show_hero:
        ui.hero("05 / LEGACY PODIUM REPLAY", "A historical model.", "A transparent replay.",
                "Explore a legacy sklearn model trained on historical 2024 qualifying ranks.")
    st.warning("Experimental model trained on historical FIA race results; not production-verified.")
    st.caption("Retrospective research only. It is not a live forecast, an approved Contract v2 model, "
               "or evidence of performance superiority.")
    try:
        experiment = development_inference.load_experiment()
    except development_inference.DevelopmentArtifactError as error:
        st.error(str(error))
        repo = Path(__file__).resolve().parents[1]
        st.code(
            "$repo = (Get-Location).Path\n"
            "$python = Join-Path $repo '.venv\\Scripts\\python.exe'\n"
            "$cache = Join-Path $env:LOCALAPPDATA 'AI2002\\FIA-2024'\n"
            "& $python modelling\\prepare_fia_evidence.py `\n"
            "  --index modelling\\data\\handoffs_2024\\audit\\fia_document_index.csv --cache $cache\n"
            "& $python modelling\\development_podium.py --development-only `\n"
            "  --packets modelling\\data\\handoffs_2024 --fia-cache $cache `\n"
            "  --output-dir modelling\\artifacts\\development\\podium_2024_qualifying",
            language="powershell",
        )
        return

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
    st.caption("Chronological whole-weekend split: 7 train / 2 validation / 3 test. "
               "Final fit uses train and validation races; test races remain held out.")

    mode = st.radio("Prediction input", ["Historical 2024 race", "Enter qualifying order"],
                    horizontal=True, key="experimental_input_mode")
    if mode == "Historical 2024 race":
        races = metadata["train_races"] + metadata["validation_races"] + metadata["test_races"]
        race_id = st.selectbox(
            "2024 Grand Prix", races,
            format_func=lambda value: value.removeprefix("2024_").replace("_gp", "").replace("_", " ").title(),
            key="experimental_race",
        )
        if st.button("Run experimental historical prediction", key="run_experimental_replay"):
            try:
                st.session_state["experimental_replay"] = development_inference.historical_race(experiment, race_id)
            except (ValueError, development_inference.DevelopmentArtifactError) as error:
                st.session_state.pop("experimental_replay", None)
                st.error(str(error))
        replay = st.session_state.get("experimental_replay")
        if replay and replay["race_id"] == race_id:
            split = replay["split"]
            status = ("HELD-OUT TEST" if split == "test" else
                      f"NON-HELD-OUT ({split.upper()}; used in final fit)")
            st.info(f"{race_id} · {status}")
            ranked = replay["predictions"]
            st.bar_chart(ranked.set_index("driver_name")["podium_probability"])
            st.dataframe(ranked, hide_index=True, width="stretch")
            if split == "test":
                picks = set(ranked.loc[ranked.is_podium_pick, "driver_number"])
                actual = set(replay["actual_podium_driver_numbers"])
                baseline_hits = len(set(replay["baseline_driver_numbers"]) & actual)
                st.metric("Held-out picks matching actual podium", f"{len(picks & actual)} / 3",
                          delta=f"qualifying baseline: {baseline_hits} / 3")
            else:
                st.caption("This model was fitted using the selected race; this replay is not held-out evaluation.")
            with st.expander("Post-prediction comparison (actual result is not a model input)"):
                st.write({"actual_podium_driver_numbers": replay["actual_podium_driver_numbers"],
                          "qualifying_baseline_driver_numbers": replay["baseline_driver_numbers"]})
    else:
        with st.form("experimental_custom_order_form"):
            ranks_csv = st.text_area(
                "Qualifying order CSV",
                value="driver_number,driver_name,qualifying_position\n",
                help="Use unique driver numbers/names and positive integer qualifying positions. "
                     "Leave position blank only for an explicitly unclassified driver.",
                key="experimental_ranks_csv",
            )
            submitted = st.form_submit_button("Run experimental prediction", key="run_experimental_custom")
        if submitted:
            try:
                drivers = development_inference.validate_custom_order(ranks_csv)
                st.session_state["experimental_custom_result"] = development_inference.predict(
                    experiment["model"], drivers)
            except (ValueError, development_inference.DevelopmentArtifactError) as error:
                st.session_state.pop("experimental_custom_result", None)
                st.error(str(error))
        result = st.session_state.get("experimental_custom_result")
        if result is not None:
            st.caption("User-supplied qualifying order · hypothetical input; no result enters the model.")
            st.bar_chart(result.set_index("driver_name")["podium_probability"])
            st.dataframe(result, hide_index=True, width="stretch")

    st.caption("Limitations: only qualifying position and an explicit unclassified indicator are features. "
               "Historical classification does not prove Contract v2 cutoff/roster availability. "
               "Probabilities are uncalibrated research outputs; no superiority over the baseline is claimed.")
