"""Public weekend discovery and strict translation to the frozen RF packet."""
from datetime import datetime, timedelta, timezone
from html import unescape
from html.parser import HTMLParser
from io import BytesIO
import json
import re
from statistics import median
from urllib.parse import quote, urlencode, urljoin

from pypdf import PdfReader
from pypdf.errors import PdfReadError

from f1_dashboard.academic_forecast import PACKET_SCHEMA, validate_packet
from f1_dashboard.contracts import utc

F1 = "https://www.formula1.com"
FIA = "https://www.fia.com"
FIA_2026 = f"{FIA}/documents/championships/fia-formula-one-world-championship-14/season/season-2026-2072/event/"
EVENTS = {
    "qatar": {"country": "Qatar", "fia": "Qatar Grand Prix", "round": 22, "f1": "qatar", "results": "qatar", "jolpica": "losail"},
    "abu-dhabi": {"country": "United Arab Emirates", "fia": "Abu Dhabi Grand Prix", "round": 23,
                  "f1": "united-arab-emirates", "results": "abu-dhabi", "jolpica": "yas_marina"},
}
TIMING = re.compile(r"(?<![:\d])([0-9]+:[0-5][0-9]\.[0-9]{3})(?![\d:])")


def plain(html):
    return " ".join(unescape(re.sub(r"<[^>]+>", " ", html)).split())


def f1_schedule(capture):
    markup = capture.html()
    candidate = re.search(r'<script[^>]*type="application/ld\+json"[^>]*>(.*?)</script>', markup, re.S)
    if not candidate:
        raise ValueError("Official Formula 1 schedule JSON-LD is unavailable.")
    doc = json.loads(candidate[1])
    events = {d["@id"].rsplit("#", 1)[-1]: d for d in doc["subEvent"]}
    if len(events) != len(doc["subEvent"]) or "Race" not in events or "Qualifying" not in events:
        raise ValueError("Official schedule is missing an unambiguous normal race or qualifying session.")
    for kind in ("Race", "Qualifying"):
        if not events[kind]["eventStatus"].endswith("/EventScheduled"):
            raise ValueError(f"Official {kind} schedule is no longer confirmed.")
    return doc, events


def fia_documents(capture):
    rows = []
    for row in re.findall(r'<li class="document-row[^>]*>(.*?)</li>', capture.html(), re.S):
        href = re.search(r'<a href="([^"]+\.pdf)"', row)
        match = re.search(r"Doc\s+(\d+)\s*-\s*(.*?)\s+Published on\s+(\d{2}\.\d{2}\.\d{2} \d{2}:\d{2})\s+(CEST|CET|UTC)\b", plain(row))
        if not href or not match:
            continue
        number, title, date, zone = match.groups()
        offset = {"UTC": 0, "CET": 1, "CEST": 2}[zone]
        stamp = datetime.strptime(date, "%d.%m.%y %H:%M").replace(tzinfo=timezone(timedelta(hours=offset)))
        rows.append({"number": int(number), "title": title, "url": urljoin(FIA, href[1]),
                     "published_utc": stamp.astimezone(timezone.utc).isoformat()})
    if not rows:
        raise ValueError("FIA document list or documented timezone is unavailable.")
    return rows


def document_for(documents, kind, *, now):
    regex = {
        "qualifying": r"(?:final qualifying classification|qualifying (?:session )?final classification)",
        "grid": r"final starting grid",
        "roster": r"entry list",
        "result": r"(?:final race classification|race final classification|final classification)",
    }[kind]
    eligible = [d for d in documents if re.fullmatch(regex + r"(?:\s*(?:[-–]\s*)?(?:v\d+|amended|revised|corrected))*",
                         d["title"], re.I) and utc(d["published_utc"]) <= now]
    if not eligible:
        raise ValueError(f"Awaiting a published FIA final {kind} document.")
    ordered = sorted(eligible, key=lambda d: (utc(d["published_utc"]), d["number"]))
    return ordered[-1]


class Tables(HTMLParser):
    def __init__(self, markup):
        super().__init__(convert_charrefs=True)
        self.tables = []
        self.table = self.row = self.cell = None
        self.feed(markup)

    def handle_starttag(self, tag, attrs):
        if tag == "table":
            self.table = []
        elif tag == "tr" and self.table is not None:
            self.row = []
        elif tag in ("th", "td") and self.row is not None:
            self.cell = []

    def handle_data(self, data):
        if self.cell is not None:
            self.cell.append(data)

    def handle_endtag(self, tag):
        if tag in ("th", "td") and self.cell is not None:
            self.row.append(" ".join(" ".join(self.cell).split()))
            self.cell = None
        elif tag == "tr" and self.row is not None:
            self.table.append(self.row)
            self.row = None
        elif tag == "table" and self.table is not None:
            self.tables.append(self.table)
            self.table = None


def classified_table(capture, required):
    tables = [t for t in Tables(capture.html()).tables if t and required <= set(t[0])]
    if len(tables) != 1:
        raise ValueError("Official Formula 1 table is absent or ambiguous.")
    headings, *data = tables[0]
    rows = [dict(zip(headings, r, strict=True)) for r in data]
    numbers = [int(r["No."]) for r in rows]
    if not 18 <= len(numbers) <= 22 or len(set(numbers)) != len(numbers):
        raise ValueError("Official table has an incomplete or inconsistent field.")
    return dict(zip(numbers, rows, strict=True))


def duration(value):
    if not TIMING.fullmatch(value):
        raise ValueError(f"Unrecognized official lap duration {value!r}.")
    minutes, seconds = value.split(":")
    return round(int(minutes) * 60 + float(seconds), 3)


def _entry_layout(page, text):
    """Separate raised numeric footnotes that layout extraction joins to a car number."""
    fragments = []

    def visit(value, matrix, position, _font, size):
        if value.strip():
            x, y = position[4:6]
            a, b, c, d, e, f = matrix
            fragments.append((value.strip(), a * x + c * y + e, b * x + d * y + f, size))

    page.extract_text(visitor_text=visit)
    for base, marker, label in zip(fragments, fragments[1:], fragments[2:]):
        number, x, y, size = base
        suffix, sx, sy, small = marker
        code, cx, cy, label_size = label
        code = re.match(r"[A-Z]{3}\b", code)
        if (not code or not re.fullmatch(r"[0-9]{1,3}", number)
                or not re.fullmatch(r"[0-9]+", suffix) or not x < sx < cx
                or not 0 < sy - y < size or abs(cy - y) > 0.5 or not small < min(size, label_size)):
            continue
        text = re.sub(rf"^([ \t]*){number}{suffix}(?=[ \t]+{code[0]}\b)",
                      rf"\g<1>{number}", text, flags=re.M)
    return text


def pdf_layout(capture, document, *, grid=False, roster=False):
    if not capture.data.startswith(b"%PDF"):
        raise ValueError("FIA document response is not an actual PDF.")
    try:
        pdf = PdfReader(BytesIO(capture.data))
        if len(pdf.pages) > 12:
            raise ValueError("FIA PDF page budget exceeded.")
        pages = []
        for page in pdf.pages:
            layout = page.extract_text(extraction_mode="plain" if grid else "layout") or ""
            if not layout.strip() and not grid:
                # FIA cover pages can expose their identifying text only in plain mode.
                layout = page.extract_text() or ""
            pages.append(_entry_layout(page, layout) if roster and layout else layout)
        text = "\n".join(pages)
    except PdfReadError as exc:
        raise ValueError("Unreadable FIA PDF.") from exc
    if not re.search(rf"\bDoc(?:ument)?\s+{document['number']}\b", text, re.I):
        raise ValueError("FIA PDF text does not confirm indexed document number.")
    return text


def fia_ranked(text):
    ranked = {}
    for match in re.finditer(r"^\s*(\d{1,2})\s+(\d{1,3})\s+[A-Za-z][^\n]*$", text, re.M):
        rank, number = map(int, match.groups())
        if number in ranked or not (1 <= rank <= 22 and 1 <= number <= 999):
            raise ValueError("Ambiguous FIA PDF classification rows.")
        ranked[number] = (rank, match[0])
    if len(ranked) < 3 or len({r for r, _ in ranked.values()}) != len(ranked):
        raise ValueError("FIA PDF layout could not establish unique ordered positions.")
    return ranked


def crosscheck_rank(table, text):
    official = fia_ranked(text)
    numbers = {n: int(r["Pos."]) for n, r in table.items() if r["Pos."].isdigit()}
    if numbers != {n: rank for n, (rank, _) in official.items()}:
        raise ValueError("FIA and Formula 1 numeric positions disagree; retain both for review.")
    return official



def grid_rows(text):
    grid, marker, tail = re.split(
        r"(DRIVERS?\s+REQUIRED\s+TO\s+START\s+FROM\s+THE\s+PIT[ -]LANE)",
        text, maxsplit=1, flags=re.I) if re.search(
            r"DRIVERS?\s+REQUIRED\s+TO\s+START\s+FROM\s+THE\s+PIT[ -]LANE", text, re.I) else (text, "", "")
    positions, pit = {}, set()
    for match in re.finditer(r"^[ \t]*(\d{1,2})[ \t]*\n[ \t]*(\d{1,3})[ \t]+[A-Za-z]",
                             grid, re.M):
        rank, number = map(int, match.groups())
        if number in positions:
            raise ValueError("FIA starting grid has duplicate driver positions.")
        positions[number] = rank
    if not positions:
        positions = {n: rank for n, (rank, _) in fia_ranked(grid).items()}
    if marker:
        section = re.split(r"^\s*(?:\*\s*PENALTIES|PENALTIES|The Stewards)", tail, maxsplit=1,
                           flags=re.M | re.I)[0]
        pit = {int(n) for n in re.findall(r"^[ \t]*(\d{1,3})[ \t]+[A-Za-z].*$", section, flags=re.M)}
        if not pit:
            raise ValueError("FIA names pit-lane starters but their car numbers are unresolved.")
    if len(set(positions.values())) != len(positions) or not all(1 <= r <= 22 for r in positions.values()):
        raise ValueError("FIA starting grid positions are ambiguous.")
    return positions, pit



def entry_roster(text):
    if not re.search(r"No\.\s+TLA\s+Driver", text):
        raise ValueError("FIA entry list heading could not be confirmed.")
    grid = re.split(r"In addition to the list of cars|The Stewards", text.split("Constructor", 1)[-1],
                    maxsplit=1, flags=re.I)[0]
    entries = {}
    for match in re.finditer(r"^[ \t]*([0-9]{1,3})[⁰¹²³⁴⁵⁶⁷⁸⁹]*[ \t]+([A-Z]{3})[ \t]+(.+?)[ \t]{2,}[A-Z]{3}\b",
                             grid, flags=re.M):
        number, code, name = match.groups()
        number = int(number)
        if not number or number in entries:
            raise ValueError("FIA entry list has duplicate or invalid car identities.")
        entries[number] = (code, name.strip())
    if not 18 <= len(entries) <= 22 or len({v[0] for v in entries.values()}) != len(entries):
        raise ValueError("FIA entry list does not contain a unique complete eligible field.")
    return entries


def source(capture, *, observed=None, published=None, companions=()):
    return {"url": capture.url, "observed_through_utc": observed,
            "published_utc": published, "capture": capture.reference,
            "companions": [r.reference for r in companions]}


def weather(rows, session, prefix):
    start, end = utc(session["date_start"]), utc(session["date_end"])
    accepted = {}
    for row in rows:
        if row["session_key"] != session["session_key"] or row["meeting_key"] != session["meeting_key"]:
            raise ValueError("Weather belongs to another session or meeting.")
        instant = utc(row["date"])
        if start <= instant <= end:
            if instant in accepted and accepted[instant] != row:
                raise ValueError("Conflicting duplicate weather observation.")
            accepted[instant] = row
    if not accepted:
        raise ValueError("No bounded weather observations.")
    result = {}
    for key, feature in (("air_temperature", "air_temp_c"), ("track_temperature", "track_temp_c"),
                         ("rainfall", "rainfall")):
        values = [r[key] for r in accepted.values() if r.get(key) is not None]
        if not values or any(type(v) not in (int, float) or not -10 <= v <= 80 for v in values):
            raise ValueError(f"Weather series {key} is missing or invalid.")
        if key == "rainfall" and not set(values) <= {0, 1}:
            raise ValueError("Unexpected rainfall coding.")
        result[f"{prefix}_{feature}"] = int(any(values)) if key == "rainfall" else median(values)
    return result, max(accepted).isoformat()


def practice_pace(table, session, laps, pit, controls):
    """Retain officially published times only when raw lap eligibility corroborates."""
    def scoped(rows):
        if any(r["session_key"] != session["session_key"] or r["meeting_key"] != session["meeting_key"]
               for r in rows):
            raise ValueError("Practice evidence mixes source sessions.")
        return rows

    race_flags = sorted((utc(row["date"]), row["flag"].upper()) for row in scoped(controls)
                        if row.get("scope") == "Track" and row.get("flag"))
    if not race_flags or not any(flag in {"GREEN", "CLEAR"} for _, flag in race_flags):
        raise ValueError("Clean practice laps cannot be verified without a track flag timeline.")
    exclusions = {(r["driver_number"], r["lap_number"]) for r in scoped(pit)}
    if any("DELETED" in r.get("message", "").upper() for r in controls):
        # Until explicit lap/deletion crosswalk exists, retain weather only.
        raise ValueError("Practice lap deletion requires independent adjudication.")
    eligible = {}
    for lap in scoped(laps):
        number = lap["driver_number"]
        best = table.get(number, {}).get("Time")
        if not best or not TIMING.fullmatch(best) or lap.get("lap_number", 0) <= 1:
            continue
        if (lap.get("is_pit_out_lap") is not False or (number, lap["lap_number"]) in exclusions
                or lap.get("lap_duration") != duration(best)
                or any(type(lap.get(f"duration_sector_{k}")) not in (int, float)
                       or not 0 < lap[f"duration_sector_{k}"] < 180 for k in (1, 2, 3))
                or not lap.get("date_start")):
            continue
        start = utc(lap["date_start"])
        end = start + timedelta(seconds=lap["lap_duration"])
        if not utc(session["date_start"]) <= start < end <= utc(session["date_end"]):
            continue
        preceding = [flag for time, flag in race_flags if time <= start]
        if (not preceding or preceding[-1] not in {"GREEN", "CLEAR"}
                or any(flag not in {"GREEN", "CLEAR"} for time, flag in race_flags if start < time <= end)):
            continue
        eligible[number] = lap["lap_duration"]
    if not eligible:
        raise ValueError("No official practice time could be verified as a clean flying lap.")
    fastest = min(eligible.values())
    return {n: round(v - fastest, 3) for n, v in eligible.items()}



class Weekend:
    """Configured 2026 event routing, independently joined by source keys and UTC."""
    def __init__(self, providers, event, *, result_mode=False):
        self.providers = providers
        self.spec = EVENTS[event]
        self.schedule_capture = providers.fetch(f"{F1}/en/racing/2026/{self.spec['f1']}", refresh=True)
        doc, self.schedule = f1_schedule(self.schedule_capture)
        params = {"year": 2026, "country_name": self.spec["country"]}
        try:
            self.sessions_capture = providers.openf1("sessions", **params)
        except ValueError:
            if not result_mode:
                raise
            # The previously captured schedule can anchor post-race identity only.
            cached = type(providers)(providers.root, offline=True)
            self.sessions_capture = cached.fetch(f"https://api.openf1.org/v1/sessions?{urlencode(params)}")
        sessions = self.sessions_capture.json()
        self.jolpica_capture = providers.fetch("https://api.jolpi.ca/ergast/f1/2026/", refresh=True)
        advertised = self.jolpica_capture.json()["MRData"]["RaceTable"]["Races"]
        confirmed = [r for r in advertised if int(r["round"]) == self.spec["round"]]
        if len(confirmed) != 1 or confirmed[0]["Circuit"]["circuitId"] != self.spec["jolpica"]:
            raise ValueError("Jolpica round or circuit disagrees with configured event.")
        round_data = confirmed[0]
        self.race_session = self._session(sessions, "Race")
        self.qualifying = self._session(sessions, "Qualifying")
        self.meeting = self.race_session["meeting_key"]
        self.base_results = f"{F1}/en/results/2026/races/{self.meeting}/{self.spec['results']}"
        # Unstarted weekends need not have result links. The race hub publishes
        # its own meetingKey in the embedded schedule metadata.
        normalized = self.schedule_capture.html().replace("\\", "")
        keys = set(re.findall(r'"meetingKey"\s*:\s*"(\d+)"', normalized))
        if keys != {str(self.meeting)}:
            raise ValueError("Formula 1 hub and OpenF1 meeting ID disagree.")
        start = utc(self.race_session["date_start"])
        if (start != utc(round_data["date"] + "T" + round_data["time"])
                or self.qualifying["meeting_key"] != self.meeting
                or self.qualifying["circuit_key"] != self.race_session["circuit_key"]):
            raise ValueError("Race start or circuit identity differs across sources.")
        self.race = {"race_id": f"2026_openf1_{self.meeting}", "name": self.spec["fia"],
                     "circuit": doc["location"]["name"], "local_date": round_data["date"],
                     "start_utc": start.isoformat()}
        self.practice = max((s for s in sessions if s["meeting_key"] == self.meeting
                            and s["session_type"] == "Practice" and not s.get("is_cancelled")
                            and utc(s["date_end"]) <= utc(self.qualifying["date_start"])),
                            key=lambda s: utc(s["date_end"]), default=None)
        self.index_url = FIA_2026 + quote(self.spec["fia"])

    def _session(self, rows, name):
        stamp = utc(self.schedule[name]["startDate"])
        matched = [s for s in rows if s["session_name"] == name and s["year"] == 2026
                   and not s.get("is_cancelled") and utc(s["date_start"]) == stamp]
        if len(matched) != 1:
            raise ValueError(f"OpenF1 {name} does not uniquely match official schedule.")
        if utc(matched[0]["date_end"]) != utc(self.schedule[name]["endDate"]):
            raise ValueError(f"OpenF1 {name} end differs from official schedule.")
        return matched[0]

    def official(self, kind, now):
        index = self.providers.fetch(self.index_url, refresh=True)
        doc = document_for(fia_documents(index), kind, now=now)
        capture = self.providers.fetch(doc["url"], refresh=True)
        text = pdf_layout(capture, doc, grid=kind == "grid", roster=kind == "roster")
        if "2026" not in text or self.spec["fia"].upper() not in " ".join(text.upper().split()):
            raise ValueError("Official PDF event identity is unresolved.")
        return index, doc, capture, text

    def status(self, now):
        status = {"race": self.race, "meeting_key": self.meeting,
                  "qualifying_start_utc": self.qualifying["date_start"],
                  "qualifying_end_utc": self.qualifying["date_end"],
                  "race_session_key": self.race_session["session_key"],
                  "qualifying_session_key": self.qualifying["session_key"],
                  "practice_session_key": self.practice["session_key"] if self.practice else None}
        try:
            capture = self.providers.fetch(self.index_url, refresh=True)
            docs = fia_documents(capture)
            for kind in ("qualifying", "grid", "result"):
                try:
                    status[kind] = document_for(docs, kind, now=now)
                except ValueError as exc:
                    status[kind] = str(exc)
        except (ValueError, OSError) as exc:
            status["fia_index"] = str(exc)
        return status

    def packet(self, stage):
        if self.providers.offline:
            raise ValueError("Offline captures are retrospective only.")
        now = datetime.now(timezone.utc)
        finish = utc(self.qualifying["date_end"])
        start = utc(self.race["start_utc"])
        if not finish <= now < start:
            raise ValueError("Awaiting completed qualifying or the pre-race window has closed.")
        qindex, qdoc, qpdf, qtext = self.official("qualifying", now)
        if not finish <= utc(qdoc["published_utc"]) < start:
            raise ValueError("Final qualifying publication falls outside the forecast window.")
        qtable = self.providers.fetch(self.base_results + "/qualifying", refresh=True)
        timed = classified_table(qtable, {"Pos.", "No.", "Q1", "Q2", "Q3"})
        official = crosscheck_rank(timed, qtext)
        rindex, rdoc, rpdf, rtext = self.official("roster", datetime.now(timezone.utc))
        entries = entry_roster(rtext)
        names = {number: name for number, (_, name) in entries.items()}
        if set(names) != set(timed) or utc(rdoc["published_utc"]) >= start:
            raise ValueError("FIA entry and official qualifying rosters differ or were published too late.")
        for number, (code, _) in entries.items():
            f1_name = timed[number].get("Driver", "")
            if f1_name and f1_name.split()[-1].upper() != code:
                raise ValueError("FIA and Formula 1 roster identity abbreviations disagree.")
        times = {}
        for n, row in timed.items():
            samples = [duration(row[k]) for k in ("Q1", "Q2", "Q3") if row[k]]
            if n in official and samples:
                fia_times = [duration(t) for t in TIMING.findall(official[n][1])]
                if sorted(fia_times) != sorted(samples):
                    raise ValueError("FIA and Formula 1 qualifying lap times disagree.")
                times[n] = min(samples)
        fastest = min(times.values())
        qweather = self.providers.openf1("weather", session_key=self.qualifying["session_key"])
        values, last_weather = weather(qweather.json(), self.qualifying, "qualifying")
        values.update(practice_air_temp_c=None, practice_track_temp_c=None, practice_rainfall=None)
        sources = {
            "schedule": source(self.schedule_capture, companions=(self.sessions_capture, self.jolpica_capture)),
            "roster": source(rpdf, published=rdoc["published_utc"], companions=(rindex, qtable)),
            "qualifying": source(qpdf, published=qdoc["published_utc"],
                                 companions=(qindex, qtable)),
            "qualifying_weather": source(qweather, observed=last_weather),
        }
        practice_gaps = {}
        if self.practice:
            try:
                fp = self.providers.openf1("weather", session_key=self.practice["session_key"])
                extra, latest = weather(fp.json(), self.practice, "practice")
                values.update(extra)
                sources["practice"] = source(fp, observed=latest)
            except (OSError, ValueError, KeyError, TypeError) as exc:
                self.providers.calls.append({"optional": "practice weather", "error": str(exc)})
            try:
                fp_number = int(self.practice["session_name"].removeprefix("Practice "))
                table = self.providers.fetch(self.base_results + f"/practice/{fp_number}", refresh=True)
                rows = classified_table(table, {"Pos.", "No.", "Time"})
                lap, pit, flags = (self.providers.openf1(endpoint, session_key=self.practice["session_key"])
                                   for endpoint in ("laps", "pit", "race_control"))
                practice_gaps = practice_pace(rows, self.practice, lap.json(), pit.json(), flags.json())
                previous = sources.get("practice")
                companions = (table, lap, pit, flags)
                if previous:
                    previous["companions"] = [r.reference for r in companions]
                else:
                    sources["practice"] = source(table, companions=(lap, pit, flags))
            except (OSError, ValueError, KeyError, TypeError) as exc:
                self.providers.calls.append({"optional": "practice pace", "error": str(exc)})
        drivers = [dict(driver_number=n, driver_name=name, qualifying_position=official[n][0] if n in times else None,
                        qualifying_gap_seconds=round(times[n] - fastest, 3) if n in times else None,
                        practice_gap_seconds=practice_gaps.get(n)) for n, name in sorted(names.items())]
        if stage == "post_grid":
            index, doc, pdf, text = self.official("grid", datetime.now(timezone.utc))
            grid_table = self.providers.fetch(self.base_results + "/starting-grid", refresh=True)
            positions = classified_table(grid_table, {"Pos.", "No."})
            numeric, pit = grid_rows(text)
            f1_numeric = {n: int(r["Pos."]) for n, r in positions.items() if r["Pos."].isdigit()}
            if numeric != f1_numeric:
                raise ValueError("FIA and Formula 1 final grid positions disagree.")
            if (set(numeric) & pit or set(numeric) | pit != set(names)
                    or set(positions) - set(names)
                    or utc(doc["published_utc"]) < utc(qdoc["published_utc"])):
                raise ValueError("Final grid contains unresolved pit-lane, roster or publication differences.")
            for row in drivers:
                number = row["driver_number"]
                row.update(grid_position=numeric[number] if number in numeric else None,
                           pit_lane=int(number in pit))
            sources["grid"] = source(pdf, published=doc["published_utc"],
                                     companions=(index, grid_table))
        cutoff = datetime.now(timezone.utc)
        packet = {"schema": PACKET_SCHEMA, "stage": stage, "race": self.race,
                  "cutoff_utc": cutoff.isoformat(), "entrant_numbers": sorted(names),
                  "weather": values, "drivers": drivers, "sources": sources}
        validate_packet(packet, stage, prospective=True, now=cutoff)
        return packet

def status_for(providers, event, now):
    """Keep official schedule and FIA status visible during live provider outages."""
    try:
        return Weekend(providers, event).status(now)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        issue = str(exc)
    spec = EVENTS[event]
    f1 = providers.fetch(f"{F1}/en/racing/2026/{spec['f1']}")
    _, schedule = f1_schedule(f1)
    result = {"name": spec["fia"], "race_start_utc": schedule["Race"]["startDate"],
              "qualifying_start_utc": schedule["Qualifying"]["startDate"],
              "qualifying_end_utc": schedule["Qualifying"]["endDate"],
              "data_readiness": issue, "schedule_provider": f1.reference}
    try:
        index = providers.fetch(FIA_2026 + quote(spec["fia"]), refresh=True)
        for kind in ("qualifying", "grid", "result"):
            try:
                result[kind] = document_for(fia_documents(index), kind, now=now)
            except ValueError as exc:
                result[kind] = str(exc)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        result["fia_index"] = str(exc)
    return result
