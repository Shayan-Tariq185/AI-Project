"""Cached Jolpica client and race-result parsing for M2 verification."""
import hashlib
import json
import time
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen


BASE_URL = "https://api.jolpi.ca/ergast/f1"


def get_json(base_dir, path, params=None, offline=False):
    base_dir = Path(base_dir)
    base_dir.mkdir(parents=True, exist_ok=True)
    request_path = path.rstrip("/") + ("?" + urlencode(params) if params else "")
    safe_name = request_path.replace("/", "_").replace("?", "_").replace("=", "_")
    cache_name = f"{safe_name}.json"
    cache = base_dir / cache_name
    if cache.exists():
        return json.loads(cache.read_text(encoding="utf-8")), cache
    if offline:
        raise FileNotFoundError(cache)

    url = BASE_URL + "/" + request_path
    for attempt in range(4):
        try:
            with urlopen(Request(url, headers={"User-Agent": "M2-Jolpica-cache/1.0"}), timeout=40) as response:
                payload = json.loads(response.read().decode("utf-8"))
            cache.write_text(json.dumps(payload, indent=2), encoding="utf-8")
            time.sleep(0.4)
            return payload, cache
        except Exception:
            if attempt == 3:
                raise
            time.sleep(2 ** attempt)


def season_round(season, round_number):
    return f"{season}/{round_number}"


def results(base_dir, season, round_number, offline=False):
    payload, cache = get_json(
        base_dir,
        f"{season_round(season, round_number)}/results.json",
        offline=offline,
    )
    races = payload["MRData"]["RaceTable"]["Races"]
    if len(races) != 1:
        raise ValueError("Jolpica did not return exactly one race")
    race = races[0]
    return {
        "race": race,
        "results": race["Results"],
        "cache": str(cache),
    }


def qualifying(base_dir, season, round_number, offline=False):
    payload, cache = get_json(
        base_dir,
        f"{season_round(season, round_number)}/qualifying.json",
        offline=offline,
    )
    races = payload["MRData"]["RaceTable"]["Races"]
    if len(races) != 1:
        raise ValueError("Jolpica did not return exactly one qualifying session")
    race = races[0]
    return {
        "race": race,
        "qualifying": race["QualifyingResults"],
        "cache": str(cache),
    }
