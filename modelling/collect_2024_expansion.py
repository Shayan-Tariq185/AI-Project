"""Cache public OpenF1 and Jolpica evidence for selected 2024 rounds."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


def collect(root):
    for country, round_number in (("Austria", 11), ("United Kingdom", 12), ("Belgium", 14), ("Singapore", 18)):
        directory = root / str(round_number)
        directory.mkdir(parents=True, exist_ok=True)
        log = []

        def fetch(name, url):
            path = directory / (name + ".json")
            metadata = path.with_suffix(".request")
            if path.is_file() and metadata.is_file():
                record = json.loads(metadata.read_bytes())
                if record["url"] == url:
                    log.append(record)
                    return json.loads(path.read_bytes())
            for attempt in range(3):
                time.sleep(1)
                try:
                    with urlopen(Request(url, headers={"User-Agent": "AI2002 archival research"}),
                                 timeout=20) as response:
                        body = response.read()
                    payload = json.loads(body)
                    break
                except (URLError, TimeoutError, ValueError) as error:
                    status = error.code if isinstance(error, HTTPError) else None
                    if attempt == 2 or status not in (None, 429, 500, 502, 503, 504):
                        log.append({"file": path.name, "url": url, "error": str(error), "http_status": status})
                        return None
                    retry = error.headers.get("Retry-After", "") if isinstance(error, HTTPError) else ""
                    time.sleep(min(int(retry), 60) if retry.isdigit() else 2 * (attempt + 1))
            record = {"file": path.name, "url": url,
                      "retrieved_at_utc": datetime.now(timezone.utc).isoformat()}
            path.write_bytes(body)
            metadata.write_text(json.dumps(record), encoding="utf-8")
            log.append(record)
            return payload

        def openf1(endpoint, **params):
            name = f"{endpoint}_{next(iter(params.values()))}"
            return fetch(name, f"https://api.openf1.org/v1/{endpoint}?{urlencode(params)}")

        sessions = openf1("sessions", year=2024, country_name=country) or []
        race = [s for s in sessions if s.get("session_name") == "Race"]
        if len(race) == 1:
            endpoints = {"Race": ("session_result", "race_control"),
                         "Qualifying": ("drivers", "laps", "weather", "session_result", "race_control", "starting_grid"),
                         "Practice 1": ("laps", "race_control"), "Practice 3": ("laps", "race_control")}
            for session in sessions:
                if session.get("meeting_key") == race[0]["meeting_key"]:
                    for endpoint in endpoints.get(session["session_name"], ()):
                        openf1(endpoint, session_key=session["session_key"])
        for kind in ("results", "qualifying"):
            fetch(f"jolpica_{kind}", f"https://api.jolpi.ca/ergast/f1/2024/{round_number}/{kind}/?limit=100")
        (directory / "requests.json").write_text(json.dumps(log, indent=2), encoding="utf-8")
        print(round_number, [(s["session_name"], s["session_key"]) for s in sessions],
              [entry for entry in log if "error" in entry], flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache", type=Path, required=True)
    collect(parser.parse_args().cache)
