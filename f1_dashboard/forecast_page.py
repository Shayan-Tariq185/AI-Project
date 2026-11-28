"""Packet entry and result comparison for the primary forecast and archive pages."""
from datetime import datetime, timezone
import json

from f1_dashboard import archive, ui
from f1_dashboard.academic_forecast import (
    PACKET_SCHEMA, compare_official_result, predict_event, validate_packet,
)
from f1_dashboard.contracts import utc

STAGES = {"Post-qualifying": "post_qualifying", "Post-grid": "post_grid"}


def packet_template(stage, prospective):
    driver = dict(driver_number=None, driver_name="", qualifying_position=None,
                  qualifying_gap_seconds=None, practice_gap_seconds=None)
    sections = ["schedule", "roster", "qualifying", "qualifying_weather"]
    if stage == "post_grid":
        driver.update(grid_position=None, pit_lane=None)
        sections.append("grid")
    return {
        "schema": PACKET_SCHEMA, "stage": stage,
        "race": dict(race_id="", name="", circuit="", local_date="", start_utc=""),
        "cutoff_utc": "", "entrant_numbers": [],
        "weather": {f"{session}_{field}": None for session in ("qualifying", "practice")
                    for field in ("air_temp_c", "track_temp_c", "rainfall")},
        "drivers": [driver],
        "sources": {section: dict(url="", observed_through_utc="", published_utc="")
                    for section in sections} if prospective else {},
    }


def render(st, *, prospective):
    kind = "Source-backed packet" if prospective else "User-entered scenario"
    st.info(f"{kind} · experimental saved Random Forest. "
            "Source evidence is supplied by the user and requires independent review.")
    if not prospective:
        st.caption("Scenario results are illustrative and cannot be saved as prospective forecasts.")
    st.caption("For archived inputs and known outcomes, open Experimental podium stages.")
    stage = STAGES[st.selectbox("Forecast stage", list(STAGES), key="packet_stage")]
    template = json.dumps(packet_template(stage, prospective), indent=2)
    st.download_button("Download blank event packet", template, file_name=f"{stage}.json",
                       mime="application/json")
    raw = st.text_area("Paste the completed event packet (JSON)", height=220, key="event_packet")
    now = datetime.now(timezone.utc)
    if not raw.strip():
        if prospective:
            st.warning("Awaiting verified upcoming data")
        return
    try:
        packet = json.loads(raw)
        validate_packet(packet, stage, prospective=prospective, now=now)
        st.caption("Packet checks passed. Confirm source documents and timestamps before use."
                   if prospective else "Scenario inputs passed schema checks.")
        reviewed = not prospective or st.checkbox(
            "I checked the event roster, documents and actual publication times.",
            key=f"review_{stage}_{archive.packet_digest(packet)}",
        )
        run = st.button("Run experimental RF forecast", key="run_event_rf", disabled=not reviewed)
        selection = (stage, prospective, raw)
        if run:
            st.session_state["academic_forecast"] = (
                selection, predict_event(packet, stage, prospective=prospective)
            )
        current = st.session_state.get("academic_forecast")
        if not reviewed or not current or current[0] != selection:
            return
        snapshot = current[1]
        ui.picks_cards(snapshot["picks"], snapshot["driver_names"], experimental=True)
        st.caption("Three unordered picks · uncalibrated scores")
        with st.expander("Driver scores and model identity"):
            st.json({"model_version": snapshot["model_version"], "scores": snapshot["scores"]})
        if prospective and st.button("Save experimental forecast to archive", key="save_event_rf"):
            if datetime.now(timezone.utc) >= utc(snapshot["race"]["start_utc"]):
                raise ValueError("Race has started. The pre-race save window is closed.")
            archive.save_snapshot(snapshot)
            st.success("Saved locally. Compare an independently sourced result in Forecast archive.")
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        st.session_state.pop("academic_forecast", None)
        st.error(f"Experimental forecast unavailable · {error}")


def render_result(st, record):
    st.info("Experimental pre-race snapshot · source evidence provided by the operator.")
    if datetime.now(timezone.utc) <= utc(record["race"]["start_utc"]):
        st.caption("Result comparison opens after race start, once the official classification is published.")
        return
    with st.expander("Compare a published official result"):
        st.caption("Verify the official classification independently. This comparison leaves the saved forecast intact.")
        st.json({"race_id": record["race"]["race_id"], "start_utc": record["race"]["start_utc"],
                 "published_utc": "", "source_url": "", "podium": []})
        with st.form(f"result_{record['forecast_id']}"):
            raw = st.text_area("Official result packet (JSON)")
            submitted = st.form_submit_button("Compare official result")
        if submitted:
            try:
                result = json.loads(raw)
                matches = compare_official_result(record, result)
                st.metric("Podium picks matched (any order)", f"{matches} / 3")
                st.write("Official driver numbers: " + ", ".join(map(str, result["podium"])))
                st.caption(f"Source supplied by operator · {result['source_url']} · {result['published_utc']}")
            except (ValueError, KeyError, TypeError, AttributeError) as error:
                st.error(str(error))
