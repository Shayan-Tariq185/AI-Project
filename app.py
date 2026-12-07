"""APEX: saved-model inference and forecast records. Run with Streamlit."""
import json

import streamlit as st

from f1_dashboard import archive, demo, ui
from f1_dashboard.contracts import matched_picks

PAGES = ["Podium prediction", "Lap-time prediction", "Forecast archive", "About the models"]

st.set_page_config(page_title="APEX | Race Intelligence", page_icon="🏎️", layout="wide")
ui.apply_theme()

# Existing browser sessions may still contain a removed navigation label.
if st.session_state.get("page") not in PAGES:
    st.session_state["page"] = PAGES[0]
with st.sidebar:
    ui.brand()
    page = st.radio("Workspace", PAGES, key="page")
    ui.sidebar_note()
ui.topline(page)


def render_archive():
    ui.hero("03 / FORECAST ARCHIVE", "Before the lights.", "After the flag.",
            "Review timestamped forecast records, compare published results and export the original inputs.")
    try:
        records, errors = archive.load_snapshots()
    except OSError as error:
        records, errors = [], [f"Could not read local archive: {error}"]
    for error in errors:
        st.warning(error)
    show_sample = st.checkbox("Show fictional archive example", value=False, key="show_archive_sample")
    if show_sample:
        records = [*records, demo.SAMPLE_FORECAST]
    records = sorted(records, key=lambda item: item["created_at_utc"], reverse=True)
    if not records:
        st.info("No saved forecasts yet. In Podium prediction, use a verified source-backed packet "
                "to save a forecast before race start. Historical replays are not pre-race saves.")
    else:
        selected = st.selectbox("Saved forecast", range(len(records)),
                                format_func=lambda i: f"{records[i]['race']['name']} · {records[i]['mode']} · {records[i]['created_at_utc']} · {records[i]['forecast_id'][:8]}",
                                key="archive_record")
        record = records[selected]
        st.subheader(record["race"]["name"])
        if record["demo"]:
            st.warning("Synthetic example — these picks and results do not demonstrate real-event forecasting.")
        ui.picks_cards(record["picks"], record["driver_names"], experimental=not record["demo"])
        st.caption(f"Mode: {record['mode']} · Model: {record['model_version']}")
        st.caption(f"Created {record['created_at_utc']} · Input cutoff {record['cutoff_utc']}")
        result = demo.DEMO_RESULTS.get(record["race"]["race_id"]) if record["demo"] else None
        if not record["demo"]:
            from f1_dashboard import forecast_page
            forecast_page.render_result(st, record)
        elif result:
            st.metric("Podium picks matched (any order)", f"{matched_picks(record['picks'], result['podium'])} / 3")
            st.write("Actual podium — fictional demo result")
            st.write(" · ".join(f"P{position}: {code}" for position, code in enumerate(result["podium"], start=1)))
            st.caption(f"{result['source']} · Available {result['available_at_utc']}")
        else:
            st.info("Awaiting an official result. This synthetic record has no result attached.")
        st.download_button("Download saved forecast JSON", json.dumps(record, indent=2),
                           file_name=f"{record['forecast_id']}.json", mime="application/json")
        with st.expander("Saved input snapshot"):
            st.json(record["input_snapshot"])
    from f1_dashboard import event_page
    event_page.render_results(st)
    ui.footer(scope="SAVED FORECASTS · EXAMPLES LABELED SEPARATELY")


def render_about():
    ui.hero("04 / INSIDE APEX", "Learn from history.", "Understand the limits.",
            "Two machine-learning tasks, three saved models and transparent held-out evaluation.")
    st.subheader("Random Forest · podium membership")
    st.write("The post-qualifying model uses qualifying performance, available practice pace and session weather. "
             "The post-grid model also uses starting-grid position and pit-lane status. Each selects three "
             "unordered drivers; scores are uncalibrated, not exact finishing positions.")
    st.caption("2023 training · early-2024 validation · late-2024 test. Each stage averaged 1.80 / 3 "
               "correct picks across 10 test races, versus 1.70 / 3 for the matched rank-only baseline.")
    st.subheader("Linear Regression · practice-lap duration")
    st.write("Circuit, dry tyre compound, tyre age and track temperature produce an estimate in seconds. "
             "The form accepts combinations covered by the training data. Wet laps, race laps and unseen "
             "circuits are outside its evaluated scope.")
    st.caption("983 repeat-circuit test laps · model MAE 2.72 s · circuit-mean baseline MAE 2.44 s. "
               "The narrower UI-supported subset contains only 36 laps; its error is reported separately.")
    st.info("Historical replay demonstrates held-out inference. A genuine upcoming forecast requires verified "
            "inputs available before its cutoff and must be saved before race start. Provider availability "
            "does not establish a completed real-event forecast.")
    with st.expander("Archived research · Qatar weather sensitivity"):
        if st.checkbox("Open saved Qatar sensitivity study", key="show_qatar_study"):
            from f1_dashboard import qatar_scenario
            qatar_scenario.render(st)
    with st.expander("Technical setup and separate production integration"):
        st.write("The saved academic models power the main prediction screens. The separate Contract v2 "
                 "production integration remains unapproved; that status does not disable academic inference.")
        st.code('& ".\\.venv\\Scripts\\python.exe" -m modelling.historical_experiments', language="powershell")
        st.caption("Rebuild only if model files are missing. See README.md for environment setup and validation.")
        from f1_dashboard import m3_bridge
        st.table(m3_bridge.artifact_status())
        st.table(m3_bridge.dependency_status())
    ui.footer(scope="ACADEMIC MODELS · HELD-OUT EVALUATION")


if page == "Podium prediction":
    mode = st.selectbox("Prediction inputs", ["Historical race", "Source-backed upcoming packet",
                                               "User-entered RF scenario", "Public event ingestion"],
                        key="forecast_mode")
    if mode == "Historical race":
        st.session_state.pop("academic_forecast", None)
        from f1_dashboard import historical_page
        historical_page.render(st, "podium")
    else:
        ui.hero("01 / EVENT FORECAST", "Before the race.", "On the record.",
                "Run a saved Random Forest using reviewed event inputs. Prospective saves require a pre-race cutoff.")
        if mode == "Public event ingestion":
            from f1_dashboard import event_page
            event_page.render(st)
        else:
            from f1_dashboard import forecast_page
            forecast_page.render(st, prospective=mode == "Source-backed upcoming packet")
    ui.footer(scope="HISTORICAL REPLAY" if mode == "Historical race" else "REVIEWED EVENT INPUTS REQUIRED")
elif page == "Lap-time prediction":
    from f1_dashboard import historical_page
    historical_page.render(st, "lap")
    ui.footer(scope="TRAINED LINEAR REGRESSION · DRY PRACTICE LAPS")
elif page == "Forecast archive":
    render_archive()
else:
    render_about()
