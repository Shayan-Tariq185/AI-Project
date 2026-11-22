"""Cross-check cached OpenF1/Jolpica podiums and keep confirmation explicit."""
import argparse
import json
from datetime import datetime, timezone
from pathlib import Path


ROOT = Path(__file__).resolve().parent


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def confirm(root=ROOT):
    root = Path(root)
    results = []
    for source_path in sorted((root / "data" / "results").glob("*_podium_source.json")):
        source = read_json(source_path)
        race_id = source["race_id"]
        podium_path = source_path.with_name(source_path.name.replace("_source.json", ".csv"))
        if podium_path.is_file():
            import pandas as pd
            podium = pd.read_csv(podium_path)
        else:
            podium = None

        country_key = race_id.removesuffix("_gp").replace("2024_", "")
        race_dir = next((p for p in (root / "data").glob("2024_*") if p.name.endswith(country_key)), None)
        jolpica_top3 = []
        if race_dir:
            jolpica_folder = race_dir / "raw" / "jolpica"
            results_files = sorted(jolpica_folder.glob("*results.json.json")) if jolpica_folder.is_dir() else []
            if results_files:
                payload = read_json(results_files[0])
                races = payload["MRData"]["RaceTable"]["Races"]
                if len(races) == 1:
                    jolpica_top3 = [
                        (int(row["position"]), int(row["number"]))
                        for row in races[0].get("Results", [])
                        if str(row.get("position", "")).isdigit() and 1 <= int(row["position"]) <= 3
                    ]

        openf1_top3 = []
        if podium is not None:
            openf1_top3 = [
                (int(row["position"]), int(row["driver_number"]))
                for row in podium.to_dict("records")
            ]

        if podium is not None and jolpica_top3:
            matches = openf1_top3 == sorted(jolpica_top3)
            source["cross_source_match"] = matches
            source["jolpica_top3"] = jolpica_top3
            source["openf1_top3"] = openf1_top3
        else:
            source["cross_source_match"] = None

        if podium is not None:
            source["record_timestamp_utc"] = datetime.now(timezone.utc).isoformat()
            source["source"] = "OpenF1 cached session_result; Jolpica cache if available"
            source["verification_status"] = (
                "cross_source_match_requires_official_penalty_review"
                if source.get("cross_source_match") is True
                else "cross_source_review_required"
            )
        source_path.write_text(json.dumps(source, indent=2), encoding="utf-8")
        results.append({"race_id": race_id, "verification_status": source["verification_status"]})
    return results


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--root", type=Path, default=ROOT)
    args = parser.parse_args()
    print(json.dumps(confirm(args.root), indent=2))


if __name__ == "__main__":
    main()
