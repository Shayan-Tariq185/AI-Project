"""Read-only display of the saved Qatar weather sensitivity analysis."""
import json
from pathlib import Path
import re

from f1_dashboard import ui
from f1_dashboard.academic_forecast import validate_packet
from f1_dashboard.contracts import utc
from f1_dashboard.event_sources import canonical, digest, enforce_url
from modelling.historical_experiments import OUTPUT, SCHEMA

EVIDENCE = Path(__file__).resolve().parents[1] / "data" / "event_evidence"
SCENARIO = EVIDENCE / "drafts" / "2026-qatar-post-qualifying-weather-scenarios.json"
STAGE = "post_qualifying"
SHA256 = re.compile(r"[a-f0-9]{64}")


def _check_provenance(record, packet):
    schema, stage, model_sha = record["model_version"].split(":")
    manifest_sha = record["training_source_manifest_sha256"]
    if (schema != SCHEMA or stage != STAGE or not SHA256.fullmatch(model_sha)
            or not SHA256.fullmatch(manifest_sha)):
        raise ValueError("Unexpected saved model identity.")
    model_root = OUTPUT / STAGE
    metadata_path = model_root / "metadata.json"
    if metadata_path.is_file():
        metadata = json.loads(metadata_path.read_text(encoding="utf-8"))
        if (metadata["schema"], metadata["stage"], metadata["hashes"]["model.joblib"],
                metadata["source_manifest_sha256"]) != (schema, stage, model_sha, manifest_sha):
            raise ValueError("Scenario and local model metadata disagree.")
    model = model_root / "model.joblib"
    if model.is_file() and digest(model.read_bytes()) != model_sha:
        raise ValueError("Local model hash differs from the saved scenario.")

    weather = record["weather_inputs"]
    saved = packet["sources"]["qualifying_weather"]
    if (weather["fresh"]["capture"] != saved["capture"]
            or weather["previous"]["capture"]["sha256"] != saved["capture"]["sha256"]
            or weather["fresh"]["observed_through_utc"] != saved["observed_through_utc"]
            or weather["fresh"]["features"] != {
                key: value for key, value in packet["weather"].items() if key.startswith("qualifying_")
            }):
        raise ValueError("Saved OpenF1 evidence references disagree.")
    references = [ref for source in packet["sources"].values()
                  for ref in [source["capture"], *source["companions"]]]
    references.extend([weather["previous"]["capture"], weather["fia_qualifying"]["capture"],
                       weather["fia_fp3_capture"]])
    for ref in references:
        enforce_url(ref["url"])
        sha = ref["sha256"]
        if not SHA256.fullmatch(sha):
            raise ValueError("Invalid source capture hash.")
        blob = EVIDENCE / "sha256" / sha
        if blob.is_file() and digest(blob.read_bytes()) != sha:
            raise ValueError("Local source capture hash mismatch.")


def load_scenario():
    envelope = json.loads(SCENARIO.read_text(encoding="utf-8"))
    record = envelope["record"]
    if envelope.keys() != {"record", "sha256"} or digest(canonical(record)) != envelope["sha256"]:
        raise ValueError("Scenario checksum mismatch.")
    if (record["kind"] != "OFFLINE NON-CERTIFIED SCENARIO ANALYSIS"
            or record["input_kind"] != "scenario" or record["weather_status"] != "disputed"
            or record["production_approved"] is not False
            or record["verified_prospective_forecast"] is not False):
        raise ValueError("Unexpected scenario scope.")
    packet = record["base_packet"]
    created = utc(record["created_utc"])
    if (record["race"] != packet["race"] or packet["race"]["race_id"] != "2026_openf1_1301"
            or packet["cutoff_utc"] != record["base_packet_evidence_cutoff_utc"]
            or len(packet["entrant_numbers"]) != 22):
        raise ValueError("Unexpected Qatar race or input packet.")
    # Validate the recorded inputs and capture declarations at generation time.
    validate_packet(packet, STAGE, prospective=True, now=created)
    _check_provenance(record, packet)

    names = record["driver_names"]
    if len(names) != 22 or names != {str(d["driver_number"]): d["driver_name"] for d in packet["drivers"]}:
        raise ValueError("Saved driver names differ from the roster.")
    cases = record["scenarios"]
    if not isinstance(cases, list) or not cases:
        raise ValueError("Missing sensitivity cases.")
    temperatures = set()
    for case in cases:
        temperature, scores, picks = case["qualifying_air_temp_c"], case["scores"], case["picks"]
        if (type(temperature) not in (int, float) or not -10 <= temperature <= 80
                or temperature in temperatures or scores.keys() != names.keys()
                or any(type(s) not in (int, float) or not 0 <= s <= 1 for s in scores.values())
                or picks != sorted(scores, key=lambda n: (-scores[n], int(n)))[:3]
                or not utc(record["started_utc"]) <= utc(case["created_at_utc"]) <= created):
            raise ValueError("Inconsistent sensitivity case or saved scores.")
        temperatures.add(temperature)
    baseline_temp = packet["weather"]["qualifying_air_temp_c"]
    baselines = [case for case in cases if case["qualifying_air_temp_c"] == baseline_temp]
    fia_low, fia_high = record["weather_inputs"]["fia_qualifying"]["air_c_min_max"]
    order_changed = len({tuple(c["picks"]) for c in cases}) > 1
    membership_changed = len({frozenset(c["picks"]) for c in cases}) > 1
    if (len(baselines) != 1 or not all(fia_low <= t <= fia_high for t in temperatures - {baseline_temp})
            or record["ordered_top_three_changed"] is not order_changed
            or record["top_three_membership_changed"] is not membership_changed):
        raise ValueError("Sensitivity summary disagrees with the saved cases.")
    return record, baselines[0]


def render(st):
    ui.section("Qatar Grand Prix · Lusail", "Qatar 2026 — Saved RF weather scenario")
    st.warning("Offline model scenario; qualifying air-temperature sources disagree (FIA vs OpenF1); "
               "not a verified prospective forecast.")
    try:
        record, baseline = load_scenario()
    except FileNotFoundError:
        st.error("Saved Qatar scenario unavailable. Restore the scenario JSON and reload this page.")
        return
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        st.error(f"Saved Qatar scenario could not be validated. {error}")
        return

    st.caption(f"Post-qualifying Random Forest · Generated {utc(record['created_utc']).isoformat()} (UTC)")
    ui.picks_cards(baseline["picks"], record["driver_names"], experimental=True)
    st.caption("Unordered selections from the disputed OpenF1 median case.")
    ui.section("Weather sensitivity", f"{len(record['scenarios'])} saved scenarios")
    rows = []
    for case in record["scenarios"]:
        temperature = case["qualifying_air_temp_c"]
        rows.append({"Air temperature (°C)": temperature,
                     "Assumption": "OpenF1 median (disputed)" if case is baseline else "FIA range test point",
                     "Top-three set vs. OpenF1": "Changed" if set(case["picks"]) != set(baseline["picks"]) else "Same"})
    st.dataframe(rows, hide_index=True)
    st.caption("FIA range test points are hypothetical inputs. Saved RF scores are uncalibrated.")
    with st.expander("Saved model and scores"):
        st.code(record["model_version"], language=None)
        st.json(baseline["scores"])
