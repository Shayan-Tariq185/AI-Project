"""Bounded public HTTP capture with timestamped, content-addressed evidence."""
from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
import json
import os
from tempfile import NamedTemporaryFile
import time

from f1_dashboard.contracts import utc

HOSTS = {"www.fia.com", "www.formula1.com", "api.openf1.org", "api.jolpi.ca"}
CAPTURE_ROOT = Path("data/event_evidence")
MAX_BYTES = 4_000_000


def digest(data):
    return sha256(data).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def enforce_url(url):
    p = urlsplit(url)
    if (p.scheme != "https" or p.hostname not in HOSTS or p.username or p.password
            or p.port not in (None, 443) or p.fragment):
        raise ValueError("Only allowlisted public HTTPS provider URLs are permitted.")


class PublicRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        enforce_url(newurl)
        if urlsplit(newurl).hostname != urlsplit(req.full_url).hostname:
            raise ValueError("Provider changed hostname during redirect.")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def publish(path, content, *, before=None):
    """Write once. Concurrent identical writes are idempotent on local NTFS."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, suffix=".tmp", delete=False) as file:
        temp = Path(file.name)
    try:
        temp.write_bytes(content)
        if before is not None and datetime.now(timezone.utc) >= before:
            raise ValueError("Publication window has closed.")
        try:
            os.link(temp, path)
        except FileExistsError:
            if path.read_bytes() != content:
                raise ValueError(f"Refused to replace immutable file {path.name}")
    finally:
        temp.unlink()
    return path


@dataclass(frozen=True)
class Capture:
    url: str
    fetched_utc: str
    sha256: str
    content_type: str
    data: bytes

    @property
    def reference(self):
        return {"url": self.url, "fetched_utc": self.fetched_utc,
                "sha256": self.sha256, "content_type": self.content_type}

    def json(self):
        return json.loads(self.data)

    def html(self):
        return self.data.decode("utf-8")


class PublicSources:
    def __init__(self, root=None, *, offline=False, opener=None, budget=24):
        self.root = Path(root) if root is not None else CAPTURE_ROOT
        self.offline = offline
        self.opener = opener or build_opener(PublicRedirect())
        self.budget = budget
        self.last_request = {}
        self.calls = []

    def _directory(self, url):
        return self.root / "captures" / digest(url.encode())

    def read_reference(self, reference):
        url = reference["url"]
        enforce_url(url)
        utc(reference["fetched_utc"])
        record = self._directory(url) / (digest(canonical(reference)) + ".json")
        if json.loads(record.read_text(encoding="utf-8")) != reference:
            raise ValueError("Capture metadata did not match its reference.")
        sha = reference["sha256"]
        if len(sha) != 64 or any(c not in "0123456789abcdef" for c in sha):
            raise ValueError("Invalid capture digest.")
        blob = self.root / "sha256" / sha
        if blob.stat().st_size > MAX_BYTES:
            raise ValueError("Cached evidence exceeds response size limit.")
        data = blob.read_bytes()
        if digest(data) != sha:
            raise ValueError("Cached evidence hash mismatch.")
        return Capture(**reference, data=data)

    def fetch(self, url, *, refresh=False):
        enforce_url(url)
        records = self._directory(url)
        if self.offline or not refresh:
            candidates = [json.loads(p.read_text(encoding="utf-8")) for p in records.glob("*.json")]
            if candidates:
                return self.read_reference(max(candidates, key=lambda x: utc(x["fetched_utc"])))
            if self.offline:
                raise ValueError(f"No capture for {url}")
        if self.budget <= 0:
            raise ValueError("Public provider request budget exhausted.")
        host = urlsplit(url).hostname
        # OpenF1 public sustained limit is 30/minute. No retry on access failures.
        time.sleep(max(0, (2.1 if host == "api.openf1.org" else 0.6)
                       - (time.monotonic() - self.last_request.get(host, 0))))
        self.last_request[host] = time.monotonic()
        self.budget -= 1
        stamp = datetime.now(timezone.utc).isoformat()
        try:
            with self.opener.open(Request(url, headers={"User-Agent": "APEX-AI2002/1.0"}), timeout=12) as response:
                if response.status != 200 or response.geturl() != url:
                    raise ValueError("Unexpected redirect or status.")
                data = response.read(MAX_BYTES + 1)
                content_type = response.headers.get("Content-Type", "")
            stamp = datetime.now(timezone.utc).isoformat()
            if len(data) > MAX_BYTES or not data:
                raise ValueError("Provider response was empty or too large.")
        except (HTTPError, URLError, TimeoutError, ValueError) as error:
            self.calls.append({"url": url, "checked_utc": stamp,
                               "status": getattr(error, "code", None), "error": str(error)})
            raise ValueError(f"{host}: {error}") from error
        capture = Capture(url, stamp, digest(data), content_type, data)
        publish(self.root / "sha256" / capture.sha256, data)
        publish(records / (digest(canonical(capture.reference)) + ".json"), canonical(capture.reference))
        self.calls.append({**capture.reference, "status": 200})
        return capture

    def openf1(self, endpoint, **params):
        if endpoint not in {"sessions", "drivers", "weather", "session_result", "laps", "pit", "race_control"}:
            raise ValueError("Unsupported OpenF1 endpoint.")
        return self.fetch(f"https://api.openf1.org/v1/{endpoint}?{urlencode(params)}", refresh=True)
