"""Cache public historical responses for the academic experiments."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import gzip
from hashlib import sha256
import html
import json
from pathlib import Path
import re
import time
from urllib.request import Request, urlopen


ARCHIVE = "https://f1archive.org/api/v1"
F1 = "https://www.formula1.com"
SNAPSHOT = Path(__file__).resolve().parent / "data" / "academic_history"


def fetch(url):
    for attempt in range(3):
        try:
            with urlopen(Request(url, headers={"User-Agent": "AI2002 academic data collection"}), timeout=20) as response:
                raw = response.read()
            return raw, {"url": url, "sha256": sha256(raw).hexdigest(),
                         "retrieved_utc": datetime.now(timezone.utc).isoformat()}
        except OSError:
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)


def archive(path):
    raw, source = fetch(f"{ARCHIVE}/{path}")
    return {"source": source, "body": raw.decode("utf-8")}


def official_grid(link):
    raw, source = fetch(F1 + link)
    page = raw.decode("utf-8").split("<script")
    markup = next(chunk for chunk in page if "<table" in chunk)
    table = re.search(r"<table\b.*?</table>", markup, re.S).group()
    notes = [html.unescape(re.sub("<[^>]+>", " ", note)).strip()
             for note in re.findall(r"<p\b[^>]*>(.*?)</p>", markup.split(table, 1)[1], re.S)]
    return {"source": source, "table": table, "notes": notes}


def save(path, value):
    payload = json.dumps(value, ensure_ascii=False, sort_keys=True).encode("utf-8")
    temporary = path.with_suffix(".tmp")
    temporary.write_bytes(gzip.compress(payload, mtime=0))
    temporary.replace(path)


def collect_event(event, grid_link, destination):
    key = event["key"]
    path = destination / f"{key}.json.gz"
    if path.exists():
        return
    sessions = {s["kind"]: s for s in event["sessions"] if s["slug"] in {"qualifying", "race"}}
    if set(sessions) != {"qualifying", "race"}:
        return
    qualifying, race = sessions["qualifying"], sessions["race"]
    practices = [s for s in event["sessions"] if s["kind"] == "practice"
                 and s["start_utc"] < qualifying["start_utc"]]
    if not practices:
        return
    practice = max(practices, key=lambda s: s["start_utc"])
    endpoints = {
        "practice": (practice, ""), "practice_laps": (practice, "/laps"),
        "practice_weather": (practice, "/weather"), "practice_control": (practice, "/race-control"),
        "qualifying": (qualifying, ""), "qualifying_results": (qualifying, "/results"),
        "qualifying_weather": (qualifying, "/weather"), "qualifying_control": (qualifying, "/race-control"),
        "race_results": (race, "/results"),
    }
    records = {"event": event, "race_start_utc": race["start_utc"]}
    errors = {}
    for name, (session, suffix) in endpoints.items():
        try:
            records[name] = archive(f"sessions/{event['year']}/{event['slug']}/{session['slug']}{suffix}")
        except OSError as error:
            errors[name] = str(error)
    if grid_link:
        try:
            records["grid"] = official_grid(grid_link)
        except (OSError, AttributeError, StopIteration) as error:
            errors["grid"] = str(error)
    records["retrieval_errors"] = errors
    save(path, records)
    print(key, errors or "cached", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=SNAPSHOT)
    parser.add_argument("--years", type=int, nargs="+", default=[2023, 2024])
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    for year in args.years:
        catalogue = archive(f"seasons/{year}/events")
        page, source = fetch(f"{F1}/en/results/{year}/races")
        links = list(dict.fromkeys(re.findall(
            rf"/en/results/{year}/races/\d+/[^/\"\s]+/race-result", page.decode("utf-8"))))
        events = [e for e in json.loads(catalogue["body"]) if not e["is_testing"]
                  and any(s["slug"] == "race" and s["status"] == "archived" for s in e["sessions"])]
        if year == 2023:
            links = [link for link in links if "/emilia-romagna/" not in link]
        if len(events) != len(links):
            raise ValueError(f"Season {year} archive and official calendar counts disagree")
        events.sort(key=lambda event: event["round"])
        grids = {e["key"]: link.removesuffix("race-result") + "starting-grid"
                 for e, link in zip(events, links, strict=True)}
        save(args.output / f"catalogue-{year}.json.gz", {"archive": catalogue, "official": source, "grids": grids})
        with ThreadPoolExecutor(max_workers=5) as pool:
            list(pool.map(lambda e: collect_event(e, grids[e["key"]], args.output), events))


if __name__ == "__main__":
    main()
