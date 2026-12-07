"""Explicit public-provider controls and reconciled prospective scores."""
from datetime import datetime, timezone

from f1_dashboard import ui
from f1_dashboard.event_ingestion import EVENTS, Weekend, status_for
from f1_dashboard.event_records import performance, reconcile, save_prospective
from f1_dashboard.event_sources import PublicSources


def render(st):
    st.info("Public-provider pipeline · saved academic Random Forest · verified pre-race evidence required")
    event = st.selectbox("Published race weekend", list(EVENTS),
                         format_func=lambda key: EVENTS[key]["fia"])
    stage = st.selectbox("Public forecast stage", ("post_qualifying", "post_grid"))
    status = st.button("Check provider availability")
    forecast = st.button("Fetch, predict and save pre-race evidence")
    if status or forecast:
        sources = PublicSources()
        try:
            if status:
                st.json(status_for(sources, event, datetime.now(timezone.utc)))
            else:
                path, envelope = save_prospective(Weekend(sources, event), stage)
                record = envelope["record"]
                model = record["forecast"]
                ui.picks_cards(model["picks"], model["driver_names"], experimental=True)
                st.caption("Raw independent RF scores are uncalibrated.")
                st.json({"path": str(path), "saved_utc": record["saved_utc"],
                         "packet_sha256": record["packet_sha256"], "scores": model["scores"]})
        except (OSError, ValueError, KeyError, TypeError) as exc:
            st.warning(f"Awaiting verified upcoming data · {exc}")
        with st.expander("Provider captures and access failures"):
            st.json(sources.calls)


def render_results(st):
    with st.expander("Provider-captured prospective forecasts and official results"):
        st.caption("The first immutable prediction per event and stage is scored against the latest verified final edition.")
        event = st.selectbox("Official result event", list(EVENTS),
                             format_func=lambda key: EVENTS[key]["fia"])
        sources = PublicSources()
        if st.button("Fetch independently published final result"):
            try:
                path, edition = reconcile(Weekend(sources, event, result_mode=True))
                st.success(f"Result edition {edition['document']['number']} stored · {path.name}")
            except (OSError, ValueError, KeyError, TypeError) as exc:
                st.warning(f"Official result unavailable · {exc}")
        report = performance(sources)
        if report["scores"]:
            st.dataframe(report["scores"], hide_index=True)
            st.json(report["aggregate"])
        else:
            st.caption("No reconciled provider-captured prospective forecasts.")
        if report["pending"]:
            st.json(report["pending"])
        for error in report["errors"]:
            st.warning(error)
