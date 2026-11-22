"""Create an 8-race verification worksheet without overwriting existing decisions."""
import csv
import json
import re
from pathlib import Path

import pandas as pd


ROOT = Path(__file__).resolve().parent
BASE_RACES = {
    "2024_bahrain_gp",
    "2024_saudi_arabia_gp",
    "2024_australia_gp",
    "2024_japan_gp",
    "2024_china_gp",
}
NEW_RACES = {
    "2024_monaco_gp",
    "2024_canada_gp",
    "2024_spain_gp",
}


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def collect_report(race_dir):
    for name in ("quality_report.json", "offline_quality_report.json", "report.json", "offline_report.json"):
        path = race_dir / name
        if path.is_file():
            return read_json(path)
    return None


def expand_register():
    verification = ROOT / "verification"
    original_issues = pd.read_csv(verification / "issues.csv")
    original_events = pd.read_csv(verification / "qualifying_lap_events.csv")

    additional_issues = []
    additional_events = []
    for race_dir in sorted((ROOT / "data").glob("2024_*")):
        report = collect_report(race_dir)
        if not report:
            continue
        race_id = report.get("race_id")
        if race_id not in NEW_RACES:
            continue
        qualifying = report.get("qualifying_session") or {}
        practice = report.get("practice_session") or {}
        race = report.get("race_session") or {}
        session_keys = (
            f"meeting={race.get('meeting_key')}; qualifying={qualifying.get('session_key')}; "
            f"race={race.get('session_key')}; practice={practice.get('session_key')}"
        )
        categories = (
            ("ENTRANTS", "Eligible entrants and normal GP sessions"),
            ("QUALIFYING", "Qualifying classification and missing values"),
            ("LAP-VALIDITY", "Qualifying valid-lap reconstruction"),
            ("PRACTICE", "Practice selection and lap validity"),
            ("WEATHER", "Qualifying weather"),
            ("GRID", "Final grid and penalties"),
            ("CUTOFF-Q", "Post-qualifying forecast cutoff"),
            ("CUTOFF-G", "Post-grid forecast cutoff"),
            ("LABELS", "Podium labels and race classification"),
        )
        for category, title in categories:
            additional_issues.append({
                "issue_id": f"{race_id}-{category}",
                "race_id": race_id,
                "category": category,
                "title": title,
                "observation": "Added for expanded 8-race M2 scope; evidence and decision remain unresolved.",
                "M2_action": "Review cached evidence and an official source; fill the reviewer, UTC, correction, and evidence fields.",
                "session_keys": session_keys,
                "source_paths": "",
                "review_status": "unresolved",
                "reviewer": "",
                "reviewed_at_utc": "",
                "confirmed_cutoff_utc": "",
                "correction_details": "",
                "evidence_and_notes": "",
            })

        if qualifying:
            control_path = race_dir / "raw" / f"race_control_session_key-{qualifying['session_key']}.json"
            if control_path.is_file():
                control = read_json(control_path)
                event_number = 1
                for row in control:
                    message = str(row.get("message", "") or "")
                    action = re.search(r"\b(DELETED|REINSTATED)\b", message, re.I)
                    if not action:
                        continue
                    car = re.search(r"\bCAR\s+(\d+)\b", message, re.I)
                    lap = re.search(r"\bLAP\s+(\d+)\b", message, re.I)
                    duration = re.search(r"\bTIME\s+(\d+:\d+(?:\.\d+)?)", message, re.I)
                    issue_id = f"{race_id}-LAP-{event_number:02d}"
                    event_number += 1
                    additional_events.append({
                        "issue_id": issue_id,
                        "race_id": race_id,
                        "session_key": qualifying["session_key"],
                        "action": action.group(1).lower(),
                        "message_utc": row.get("date"),
                        "driver_number": int(car.group(1)) if car else "",
                        "driver_name": "",
                        "identity_basis": "CAR number parsed from message" if car else "unidentified",
                        "identity_conflict": "False",
                        "lap_number": int(lap.group(1)) if lap else "",
                        "reported_lap_time": duration.group(1) if duration else "",
                        "message": message,
                        "source_path": f"data/{race_dir.name}/raw/{control_path.name}",
                        "source_row_1_based": control.index(row) + 1,
                        "review_status": "unresolved",
                        "reviewer": "",
                        "reviewed_at_utc": "",
                        "confirmed_cutoff_utc": "",
                        "correction_details": "",
                        "evidence_and_notes": "",
                    })

    expanded_issues = pd.concat(
        [original_issues, pd.DataFrame(additional_issues)],
        ignore_index=True,
    )
    expanded_events = pd.concat(
        [original_events, pd.DataFrame(additional_events)],
        ignore_index=True,
    )
    expanded_issues.drop_duplicates("issue_id", keep="first", inplace=True)
    expanded_events.drop_duplicates("issue_id", keep="first", inplace=True)

    expanded_issues.to_csv(verification / "issues_expanded.csv", index=False)
    expanded_events.to_csv(verification / "qualifying_lap_events_expanded.csv", index=False)
    report = {
        "scope": "5 original races plus Monaco, Canada and Spain",
        "original_issue_count": len(original_issues),
        "expanded_issue_count": len(expanded_issues),
        "original_event_count": len(original_events),
        "expanded_event_count": len(expanded_events),
        "automatic_approval": False,
        "new_races": sorted(NEW_RACES),
    }
    (verification / "expanded_scope.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    return report


def main():
    print(json.dumps(expand_register(), indent=2))


if __name__ == "__main__":
    main()
