"""Checkout and content-integrity checks for the frozen academic snapshot."""
import json
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest

from modelling import historical_data, historical_experiments


@pytest.mark.parametrize("autocrlf", ["true", "input", "false"])
def test_checked_out_grid_decisions_match_raw_digest(autocrlf):
    source = historical_data.DATA
    relative = source.relative_to(source.parents[2]) / "grid_decisions.json"
    expected = json.loads((source / "manifest.json").read_bytes())[relative.name]

    # CreateProcess requires a short working directory on Windows even when file I/O
    # supports long paths. Keep the Git exercise independent of pytest's --basetemp.
    with TemporaryDirectory(prefix="apex-git-") as temporary:
        worktree = Path(temporary)
        checkout = worktree / relative
        checkout.parent.mkdir(parents=True)
        checkout.write_bytes((source / checkout.name).read_bytes())
        (worktree / ".gitattributes").write_bytes((source.parents[2] / ".gitattributes").read_bytes())

        def git(*args):
            subprocess.run(["git", "-c", f"core.autocrlf={autocrlf}", *args], cwd=worktree,
                           check=True, capture_output=True)

        git("init", "--quiet")
        git("add", "--", relative.as_posix())
        checkout.unlink()
        git("checkout-index", "--", relative.as_posix())
        assert historical_data.digest(checkout) == expected


def test_grid_snapshot_rejects_changed_content(tmp_path, monkeypatch):
    source = historical_data.DATA
    name = "grid_decisions.json"
    expected = json.loads((source / "manifest.json").read_bytes())[name]
    (tmp_path / "manifest.json").write_text(json.dumps({name: expected}), encoding="utf-8")
    decisions = json.loads((source / name).read_bytes())
    decisions.clear()
    (tmp_path / name).write_bytes(json.dumps(decisions).encode("utf-8"))
    monkeypatch.setattr(historical_data, "DATA", tmp_path)

    with pytest.raises(ValueError, match=r"Snapshot SHA-256 mismatch for grid_decisions\.json"):
        historical_data.build_tables()


@pytest.mark.parametrize("newline", [b"\n", b"\r\n"])
def test_source_manifest_keeps_frozen_provenance(tmp_path, monkeypatch, newline):
    source = historical_data.DATA / "manifest.json"
    lf = source.read_bytes().replace(b"\r\n", b"\n")
    (tmp_path / source.name).write_bytes(lf.replace(b"\n", newline))
    monkeypatch.setattr(historical_experiments, "DATA", tmp_path)

    assert historical_experiments.source_manifest_digest() == (
        "624e9f14caa5b326e979b106e974271589e20253f8f8f4e75882435577f9c9a0"
    )
