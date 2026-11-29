"""Collect the M2 pilot scope and fetch the extra sources needed for lap data."""
import argparse
import json
from pathlib import Path

from openf1_prototype import Client, build
from collect_pilot import race_quality
from jolpica import results as jolpica_results, qualifying as jolpica_qualifying


ROOT = Path(__file__).resolve().parent
RACES = (
    "Bahrain",
    "Saudi Arabia",
    "Australia",
    "Japan",
    "China",
    "Miami",
    "Emilia Romagna",
    "Monaco",
    "Canada",
    "Spain",
)
ROUND_BY_COUNTRY = {
    "Bahrain": 1,
    "Saudi Arabia": 2,
    "Australia": 3,
    "Japan": 4,
    "China": 5,
    "Miami": 6,
    "Emilia Romagna": 7,
    "Monaco": 8,
    "Canada": 9,
    "Spain": 10,
}


def collect(root=ROOT, offline=False, countries=RACES):
    root = Path(root)
    results = []
    for country in countries:
        output = root / "data" / f"2024_{country.lower().replace(' ', '_')}"
        client = Client(output / "raw", offline=offline)
        data, report = build(client, 2024, country)
        if data is not None:
            practice = report["practice_session"]
            qualifying = report["qualifying_session"]
            race = report["race_session"]
            if practice:
                client.get("stints", session_key=practice["session_key"])
                client.get("weather", session_key=practice["session_key"])
            client.get("stints", session_key=race["session_key"])
            data.to_csv(output / "draft_entrants.csv", index=False)
            tables, labels = race_quality(client, data, report)
            for stage, table in tables.items():
                table.to_csv(output / f"{stage}_entrants.csv", index=False)
            labels.to_csv(output / "podium_labels.csv", index=False)

            jolpica_dir = output / "raw" / "jolpica"
            try:
                round_number = ROUND_BY_COUNTRY[country]
                race_payload = jolpica_results(jolpica_dir, 2024, round_number, offline=offline)
                quali_payload = jolpica_qualifying(jolpica_dir, 2024, round_number, offline=offline)
                report["jolpica_crosscheck"] = {
                    "race": race_payload["cache"],
                    "qualifying": quali_payload["cache"],
                }
            except (FileNotFoundError, KeyError, ValueError) as exc:
                report["jolpica_crosscheck"] = {
                    "status": "missing_or_unverified",
                    "error": str(exc),
                }
        else:
            report = {
                "race_id": f"2024_{country.lower().replace(' ', '_')}_gp",
                "collection_status": "failed_requires_M2",
                "requires_M2_verification": True,
                "blocking": ["Normal Grand Prix sessions were not returned by the cache/API"],
            }
        report["requests"] = client.calls
        report["offline"] = offline
        report["M2_approved"] = False
        report["requires_M2_verification"] = True
        output.mkdir(parents=True, exist_ok=True)
        (output / ("offline_report.json" if offline else "report.json")).write_text(
            json.dumps(report, indent=2, allow_nan=False),
            encoding="utf-8",
        )
        results.append(report)
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true")
    parser.add_argument("--country", action="append", dest="countries")
    args = parser.parse_args()
    countries = tuple(args.countries) if args.countries else RACES
    reports = collect(ROOT, offline=args.offline, countries=countries)
    successful = sum(report.get("collection_status") != "failed_requires_M2" for report in reports)
    print(json.dumps({
        "requested_races": len(reports),
        "successful_drafts": successful,
        "offline": args.offline,
        "approved": False,
    }, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
