"""Offline tests for the hash-pinned source cache used by RF rebuilds."""
import hashlib

import pytest

from prepare_fia_evidence import ensure_pdf


class Response:
    def __init__(self, body):
        self.body = body

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False

    def read(self):
        return self.body


def test_download_verifies_and_caches_official_pdf(tmp_path):
    body = b"%PDF-1.4 official test fixture"
    record = {"cache_name": "official.pdf", "document_url": "https://fia.example/official.pdf",
              "pdf_sha256": hashlib.sha256(body).hexdigest()}
    calls = []

    def opener(request, timeout):
        calls.append((request.full_url, timeout))
        return Response(body)

    path = ensure_pdf(tmp_path, record, opener=opener, sleep=lambda _seconds: None)
    assert path.read_bytes() == body
    assert len(calls) == 1
    assert ensure_pdf(tmp_path, record, opener=lambda *_a, **_k: pytest.fail("cache should be reused")) == path


def test_bad_download_or_corrupt_cache_fails_closed(tmp_path):
    body = b"%PDF-test"
    record = {"cache_name": "official.pdf", "document_url": "https://fia.example/official.pdf",
              "pdf_sha256": hashlib.sha256(body).hexdigest()}
    with pytest.raises(ValueError, match="hash mismatch"):
        ensure_pdf(tmp_path, {**record, "pdf_sha256": "0" * 64},
                   opener=lambda *_a, **_k: Response(body), sleep=lambda _seconds: None)
    (tmp_path / "official.pdf").write_bytes(b"corrupt")
    with pytest.raises(ValueError, match="Cached FIA PDF hash mismatch"):
        ensure_pdf(tmp_path, record, opener=lambda *_a, **_k: pytest.fail("invalid cache must fail"))
