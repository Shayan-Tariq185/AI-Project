"""Download and verify the official FIA PDFs needed to reproduce the dev RF.

Downloads only qualifying classifications and final race classifications from
the checked-in, hash-pinned 2024 FIA document index. Cache is user-selected and
must live outside the repository. No review, approval, or model fitting occurs.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import os
from pathlib import Path
import random
import tempfile
import time
from urllib.request import Request, urlopen


def digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def ensure_pdf(cache: Path, record: dict, *, opener=urlopen, attempts: int = 4,
               sleep=time.sleep) -> Path:
    name = Path(record["cache_name"]).name
    expected = record["pdf_sha256"].strip().lower()
    if not name.lower().endswith(".pdf") or len(expected) != 64:
        raise ValueError(f"Invalid indexed FIA PDF record: {record.get('cache_name')}")
    path = cache / name
    if path.exists():
        if digest(path) != expected:
            raise ValueError(f"Cached FIA PDF hash mismatch; move it aside and retry: {path}")
        return path

    cache.mkdir(parents=True, exist_ok=True)
    error = None
    for attempt in range(attempts):
        try:
            request = Request(record["document_url"], headers={
                "User-Agent": "AI2002-F1-educational-project/1.0 (source verification)",
                "Accept": "application/pdf,*/*;q=0.8",
            })
            with opener(request, timeout=45) as response:
                payload = response.read()
            if not payload.startswith(b"%PDF"):
                raise ValueError(f"FIA returned a non-PDF response for {record['document_url']}")
            actual = hashlib.sha256(payload).hexdigest()
            if actual != expected:
                raise ValueError(f"Downloaded FIA PDF hash mismatch for {record['document_url']}: {actual}")
            fd, tmp_name = tempfile.mkstemp(prefix=f".{name}.", suffix=".part", dir=cache)
            try:
                with os.fdopen(fd, "wb") as stream:
                    stream.write(payload)
                    stream.flush()
                    os.fsync(stream.fileno())
                Path(tmp_name).replace(path)
            finally:
                Path(tmp_name).unlink(missing_ok=True)
            return path
        except ValueError:
            raise
        except Exception as exc:  # network/HTTP errors are retried with bounded backoff
            error = exc
            if attempt + 1 < attempts:
                sleep(min(8, 2 ** attempt) + random.random() * 0.25)
    raise RuntimeError(f"Unable to retrieve {record['document_url']} after {attempts} attempts: {error}")


def prepare(index: Path, cache: Path) -> list[Path]:
    from pypdf import PdfReader

    with index.open(newline="", encoding="utf-8-sig") as stream:
        records = [row for row in csv.DictReader(stream)
                   if row.get("kind") in {"qualifying", "race"}]
    race_ids = {row.get("race_id") for row in records}
    if len(race_ids) != 12 or len(records) != 24:
        raise ValueError(f"Expected qualifying and race PDFs for 12 races; indexed {len(records)} PDFs / {len(race_ids)} races")
    paths = []
    for row in records:
        if not row.get("document_url") or not row.get("pdf_sha256"):
            raise ValueError(f"FIA index record lacks a URL/hash: {row}")
        pdf = ensure_pdf(cache, row)
        text = "\n".join(page.extract_text(extraction_mode="layout") or ""
                           for page in PdfReader(pdf).pages)
        if not text.strip():
            raise ValueError(f"No text could be extracted from FIA source: {pdf}")
        txt = pdf.with_suffix(".txt")
        txt.write_text(text, encoding="utf-8", newline="\n")
        paths.append(pdf)
    return paths


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--index", type=Path, default=Path("data/handoffs_2024/audit/fia_document_index.csv"))
    parser.add_argument("--cache", type=Path, required=True, help="External cache directory; not a project path")
    args = parser.parse_args()
    cache, index = args.cache.resolve(), args.index.resolve()
    if cache == index.parent or index.is_relative_to(cache):
        parser.error("FIA evidence cache must be separate from the checked-in source index")
    if cache.is_relative_to(Path(__file__).resolve().parents[1]):
        parser.error("Choose an external user cache, not a repository directory")
    paths = prepare(index, cache)
    print(f"Verified {len(paths)} official FIA PDFs and extracted text under: {cache}")
    print("Sources are hash checked; this command does not approve evidence or train a model.")


if __name__ == "__main__":
    main()
