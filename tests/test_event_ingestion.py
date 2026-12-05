"""Tests for provider captures, parsing and release gates. All responses are fixtures."""
from datetime import datetime, timezone
import json
from urllib.error import HTTPError

import pytest

from f1_dashboard.contracts import utc
from f1_dashboard.event_ingestion import (
    _entry_layout, classified_table, document_for, entry_roster, fia_documents, grid_rows,
    pdf_layout, practice_pace, weather,
)
from f1_dashboard.event_records import classification, compare
from f1_dashboard.event_sources import Capture, PublicSources, canonical, digest, publish
from modelling.release_gates import gate_report


class Response:
    status = 200
    headers = {"Content-Type": "application/json"}

    def __init__(self, url, body):
        self.url, self.body = url, body

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self, size):
        return self.body[:size]

    def geturl(self):
        return self.url


class Transport:
    def __init__(self, body=b"[]", status=200):
        self.body, self.status, self.calls = body, status, 0

    def open(self, request, timeout):
        self.calls += 1
        if self.status != 200:
            raise HTTPError(request.full_url, self.status, "fixture", {}, None)
        return Response(request.full_url, self.body)


def capture(content, **extra):
    raw = content.encode()
    return Capture("https://www.fia.com/fixture", "2026-11-28T20:00:00Z", digest(raw),
                   "text/html", raw, **extra)


def test_cache_offline_hash_retries_and_public_hosts(tmp_path):
    t = Transport()
    source = PublicSources(tmp_path, opener=t)
    url = "https://api.openf1.org/v1/sessions?year=2026"
    response = source.fetch(url)
    assert source.fetch(url) == response
    assert PublicSources(tmp_path, offline=True).fetch(url) == response and t.calls == 1
    with pytest.raises(ValueError, match="allowlisted"):
        source.fetch("https://www.fia.com.example.org/a")
    (tmp_path / "sha256" / response.sha256).write_bytes(b"modified")
    with pytest.raises(ValueError, match="hash mismatch"):
        source.read_reference(response.reference)
    for status in (401, 403, 429):
        denied = Transport(status=status)
        adapter = PublicSources(tmp_path, opener=denied)
        with pytest.raises(ValueError, match=str(status)):
            adapter.fetch(url, refresh=True)
        assert denied.calls == 1
        assert adapter.calls[-1]["status"] == status


def test_publication_timezone_future_revision_and_grid():
    def note(num, title, date):
        return (f'<li class="document-row key-{num}"><a href="/{num}.pdf">'
                f'Doc {num} - {title}</a> Published on <span>{date}</span> CET </li>')
    markup = note(33, "Final Starting Grid", "29.11.26 15:00") + note(
        40, "Final Starting Grid - Revised", "29.11.26 16:00") + note(
        90, "Final Sprint Starting Grid", "28.11.26 15:00")
    docs = fia_documents(capture(markup))
    assert document_for(docs, "grid", now=utc("2026-11-29T14:01:00Z"))["number"] == 33
    assert document_for(docs, "grid", now=utc("2026-11-29T15:01:00Z"))["number"] == 40
    with pytest.raises(ValueError, match="Awaiting"):
        document_for(docs, "grid", now=utc("2026-11-29T13:59:00Z"))
    numeric, pit = grid_rows("1\n33 Driver A\nTeam\n2\n44 Driver B\n"
                             "DRIVERS REQUIRED TO START FROM THE PIT LANE\n12 Driver C *\n"
                             "* PENALTIES\n")
    assert (numeric, pit) == ({33: 1, 44: 2}, {12})


@pytest.mark.parametrize("raised, number", [(True, 42), (False, 427)])
def test_entry_list_distinguishes_raised_footnotes_from_baseline_digits(raised, number):
    class Page:
        def extract_text(self, *, visitor_text):
            for value, x, y, size in (
                ("42", 10, 50, 12), ("7", 23, 53 if raised else 50, 8 if raised else 12),
                ("ABC Example Driver GBR", 30, 50, 12),
            ):
                visitor_text(value, [1, 0, 0, 1, 0, 0], [1, 0, 0, 1, x, y], None, size)

    other = "\n".join(f"{n}  A{chr(65 + n)}Z  Driver {n}  GBR" for n in range(1, 21))
    layout = "No. TLA Driver Nat Team Constructor\n427  ABC Example Driver  GBR\n"
    layout += "123²  XYZ Other Driver  GBR\n" + other
    parsed = entry_roster(_entry_layout(Page(), layout))
    assert set(parsed) == {*range(1, 21), number, 123}
    assert parsed[number] == ("ABC", "Example Driver")
    with pytest.raises(ValueError, match="duplicate"):
        entry_roster(_entry_layout(Page(), layout + f"\n{number}  QRS Duplicate Driver  GBR"))


def test_fia_layout_recovers_identity_from_plain_cover_page(monkeypatch):
    class Cover:
        def extract_text(self, *, extraction_mode="plain"):
            return "2026 QATAR GRAND PRIX\nDocument 38" if extraction_mode == "plain" else ""

    class Timings:
        def extract_text(self, *, extraction_mode):
            assert extraction_mode == "layout"
            return "1   63   George RUSSELL"

    monkeypatch.setattr("f1_dashboard.event_ingestion.PdfReader",
                        lambda _: type("Pdf", (), {"pages": [Cover(), Timings()]})())
    assert pdf_layout(capture("%PDF"), {"number": 38}) == (
        "2026 QATAR GRAND PRIX\nDocument 38\n1   63   George RUSSELL"
    )


def test_weather_window_and_practice_validity():
    start, end = "2026-11-27T13:30:00Z", "2026-11-27T14:30:00Z"
    keys = {"meeting_key": 1301, "session_key": 4}
    session = {**keys, "date_start": start, "date_end": end}
    sample = {**keys, "air_temperature": 23, "track_temperature": 30, "rainfall": 0}
    result, latest = weather([{**sample, "date": start}, {**sample, "date": end, "rainfall": 1},
                              {**sample, "date": "2026-11-27T14:31:00Z", "air_temperature": 70}],
                             session, "qualifying")
    assert result["qualifying_air_temp_c"] == 23
    assert result["qualifying_rainfall"] == 1 and utc(latest) == utc(end)
    lap = {**keys, "driver_number": 44, "lap_number": 2, "is_pit_out_lap": False,
           "date_start": "2026-11-27T14:00:00Z", "lap_duration": 80.0,
           "duration_sector_1": 26, "duration_sector_2": 27, "duration_sector_3": 27}
    flag = {**keys, "date": start, "scope": "Track", "flag": "GREEN"}
    table = {44: {"Time": "1:20.000"}}
    assert practice_pace(table, session, [lap], [], [flag]) == {44: 0.0}
    with pytest.raises(ValueError, match="flying lap"):
        practice_pace(table, session, [lap], [lap], [flag])
    with pytest.raises(ValueError, match="flying lap"):
        practice_pace(table, session, [lap], [], [flag, {**flag, "flag": "RED", "date": lap["date_start"]}])


def test_official_classification_dns_dnf_dsq_and_disagreement():
    headers = ("Pos.", "No.", "Time / Retired")
    cells = lambda tag, values: "<tr>" + "".join(f"<{tag}>{v}</{tag}>" for v in values) + "</tr>"
    rows = [(str(i), i, "1:33:38.000") if i <= 17 else ("NC", i, ("DNF", "DSQ", "DNS")[i - 18])
            for i in range(1, 21)]
    html = "<table>" + cells("th", headers) + "".join(cells("td", r) for r in rows) + "</table>"
    table = classified_table(capture(html), set(headers))
    fia = "\n".join(f"{i} {i} Driver {i}" for i in range(1, 18))
    outcome = classification(table, fia)
    assert [r["status"] for r in outcome[-3:]] == ["DNF", "DSQ", "DNS"]
    with pytest.raises(ValueError, match="disagree"):
        classification(table, fia + "\n18 18 Driver")
    race = dict(race_id="test-event", start_utc="2026-11-29T16:00:00Z")
    forecast = {"record": {"saved_utc": "2026-11-29T14:00:00Z",
                           "forecast": {"race": race, "driver_names": {str(i): str(i) for i in range(1, 21)},
                                        "input_snapshot": {"stage": "post_qualifying"}, "picks": ["1", "3", "8"]}}}
    result = {"race": race, "rows": outcome, "edition": "fixture"}
    assert compare(forecast, result)["hits"] == 2
    with pytest.raises(ValueError, match="unknown"):
        compare(forecast, {**result, "rows": [{**outcome[0], "driver_number": 21}, *outcome[1:]]})
    with pytest.raises(ValueError, match="omits"):
        compare(forecast, {**result, "rows": outcome[:-1]})


def test_gate_report_does_not_equate_objective_tests_with_approval(tmp_path):
    report = gate_report(model_dir=tmp_path)
    assert report["production_state"] == "UNAPPROVED"
    assert report["checks"]["historical_source_integrity"]["state"] == "PASS"
    assert report["checks"]["academic_model_lap"]["state"] == "FAIL"
    assert report["checks"]["contract_v2_handoff_checks"]["state"] == "UNKNOWN"
    assert report["checks"]["independent_authorized_signoff"]["state"] == "REQUIRES REVIEW"


def test_immutable_publish_duplicate_and_closed_window(tmp_path):
    path = tmp_path / "evidence.json"
    first = canonical({"version": 1})
    assert publish(path, first) == publish(path, first)
    with pytest.raises(ValueError, match="Refused"):
        publish(path, canonical({"version": 2}))
    with pytest.raises(ValueError, match="window"):
        publish(tmp_path / "late.json", first, before=datetime(2020, 1, 1, tzinfo=timezone.utc))
    assert path.read_bytes() == first


def test_immutable_publish_with_long_evidence_path(tmp_path):
    path = tmp_path / ("provider-" + "p" * 110) / ("weekend-" + "w" * 110) / ("a" * 64 + ".json")
    assert len(str(path)) > 260
    original = b'{"evidence":"original"}\n'
    assert publish(path, original) == path
    assert publish(path, original) == path
    with pytest.raises(ValueError, match="Refused to replace immutable file"):
        publish(path, b'{"evidence":"changed"}\n')
    assert path.read_bytes() == original
    assert list(path.parent.iterdir()) == [path]


def test_weekend_translates_two_separate_frozen_stages(monkeypatch):
    from f1_dashboard.event_ingestion import Weekend
    from f1_dashboard.academic_forecast import validate_packet

    def api(url, data):
        return Capture(
            url, "2025-01-02T20:00:00Z", digest(json.dumps(data).encode()),
            "application/json", json.dumps(data).encode())

    when = "2025-01-01T19:00:00Z"
    finish = "2025-01-01T18:00:00Z"
    begin = "2025-01-01T17:00:00Z"
    assignment = {"meeting_key": 7, "session_key": 101}
    numbers = [*range(1, 20), 141]
    qualified = {n: {"Pos.": str(rank), "Q1": f"1:20.{rank:03}", "Q2": "", "Q3": ""}
                 for rank, n in enumerate(numbers, 1)}
    grid_rows_fixture = {n: {"Pos.": str(n)} for n in numbers[:-1]}
    qualifying_pdf = "\n".join(f"{rank} {n} Driver {n}    1:20.{rank:03}"
                                for rank, n in enumerate(numbers, 1))
    entry_pdf = "No.   TLA   Driver   Nat   Team   Constructor\n" + "\n".join(
        f"{n}  AA{chr(65 + rank)}  Driver {n}   AAA    Team" for rank, n in enumerate(numbers))
    entry_pdf += "\nIn addition to the list of cars\n134 AAA Reserve   AAA    Team"
    grid_pdf = "\n".join(f"{n}\n{n} Driver" for n in numbers[:-1])
    grid_pdf += "\nDRIVERS REQUIRED TO START FROM THE PIT LANE\n141 Driver\n* PENALTIES"
    f1 = api("https://www.formula1.com/test", [])
    fia = api("https://www.fia.com/test", [])
    openf1 = api("https://api.openf1.org/test", [])
    monkeypatch.setattr("f1_dashboard.event_ingestion.classified_table",
                        lambda c, columns: qualified if "Q1" in columns else grid_rows_fixture)

    class FixtureSources:
        offline = False

        def fetch(self, url, **kwargs):
            return f1

        def openf1(self, endpoint, **kwargs):
            if endpoint == "drivers":
                return api(openf1.url, [{**assignment, "driver_number": n, "full_name": f"Driver {n}"}
                                       for n in numbers])
            return api(openf1.url, [{**assignment, "date": finish, "air_temperature": 25,
                                    "track_temperature": 29, "rainfall": 0}])

    weekend = object.__new__(Weekend)
    weekend.providers = FixtureSources()
    weekend.race = {"race_id": "fixture", "local_date": "2099-11-29", "start_utc": "2099-11-29T15:00:00Z",
                    "name": "Fixture", "circuit": "Fixture"}
    weekend.base_results = "https://www.formula1.com/test"
    weekend.meeting = 7
    weekend.practice = None
    weekend.qualifying = {**assignment, "date_start": begin, "date_end": finish}
    weekend.schedule_capture = weekend.sessions_capture = weekend.jolpica_capture = f1

    def official(kind, _):
        return fia, {"published_utc": when}, fia, {"qualifying": qualifying_pdf, "grid": grid_pdf, "roster": entry_pdf}[kind]

    weekend.official = official
    for stage in ("post_qualifying", "post_grid"):
        packet = weekend.packet(stage)
        frame = validate_packet(packet, stage, prospective=True, now=utc(packet["cutoff_utc"]))
        assert frame.qualifying_gap_seconds.iloc[1] == pytest.approx(.001)
        assert len(frame) == 20 and packet["entrant_numbers"][-1] == 141
        assert ("grid_position" in frame) == (stage == "post_grid")
        if stage == "post_grid":
            assert frame.pit_lane.iloc[-1] == 1 and packet["drivers"][-1]["grid_position"] is None
    weekend.official = lambda *_: (_ for _ in ()).throw(ValueError("awaiting official grid"))
    with pytest.raises(ValueError, match="awaiting"):
        weekend.packet("post_grid")

def test_reconcile_reads_official_table_and_appends_new_document(tmp_path):
    from f1_dashboard.event_records import read_result, reconcile

    tags = lambda key, values: "<tr>" + "".join(f"<{key}>{v}</{key}>" for v in values) + "</tr>"

    def table(roster):
        headings = tags("th", ("Pos.", "No.", "Time / Retired"))
        rows = [tags("td", (rank, n, "+0.001")) for rank, n in enumerate(roster, 1)]
        return ("<table>" + headings + "".join(rows) + "</table>").encode()

    source = PublicSources(tmp_path, opener=Transport())
    index = source.fetch("https://www.fia.com/test-index")
    pdf = source.fetch("https://www.fia.com/test-document")
    start = "2025-01-01T10:00:00Z"
    weekend = type("WeekendFixture", (), {})()
    weekend.providers = source
    weekend.race = {"race_id": "result-fixture", "start_utc": start}
    weekend.race_session = {"date_end": "2025-01-01T13:00:00Z"}
    weekend.base_results = "https://www.formula1.com/test"

    def edition(number, roster, published):
        doc = {"number": number, "published_utc": published}
        text = "\n".join(f"{rank} {n} Driver {n}" for rank, n in enumerate(roster, 1))
        weekend.official = lambda *_: (index, doc, pdf, text)
        source.opener.body = table(roster)

    roster = list(range(1, 21))
    edition(100, roster, "2025-01-01T14:00:00Z")
    first, record = reconcile(weekend)
    assert record["document"]["number"] == 100
    assert reconcile(weekend)[0] == first
    old = first.read_bytes()
    reversed_top = [2, 1, *roster[2:]]
    edition(100, reversed_top, "2025-01-01T14:00:00Z")
    with pytest.raises(ValueError, match="new FIA document"):
        reconcile(weekend)
    edition(101, reversed_top, "2025-01-01T14:10:00Z")
    second, record = reconcile(weekend)
    assert second != first and first.read_bytes() == old
    assert read_result(second, source)["record"] == record
    assert next(r for r in record["rows"] if r["position"] == 1)["driver_number"] == 2
