"""Create a clean source-only submission tree and verify its SHA-256 inventory."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parents[1]
SUFFIXES = {".py", ".md", ".txt", ".cmd", ".toml", ".css", ".svg", ".ttf",
            ".png", ".csv", ".json", ".gz", ".docx", ".pptx", ".ini"}


def release_candidates(root):
    command = ["git", "-C", str(root), "ls-files", "-z", "--cached", "--others", "--exclude-standard"]
    names = subprocess.check_output(command).decode("utf-8").split("\0")
    relative = sorted({Path(name) for name in names if name})
    denied = {"artifacts", "event_evidence", "saved_forecasts", "submission-staging", "__pycache__",
              ".venv", ".pytest_cache", ".git", "secrets.toml"}
    return [p for p in relative if (p.suffix in SUFFIXES or p.name in {".gitignore", ".gitattributes"})
            and p != Path("delivery/SUBMISSION_MANIFEST.json")
            and not denied.intersection(p.parts) and (root / p).is_file()
            and (root / p).resolve().is_relative_to(root.resolve()) and not (root / p).is_symlink()]


def checksum(path):
    with path.open("rb") as file:
        return sha256(file.read()).hexdigest()


def verify(output):
    manifest = json.loads((output / "SUBMISSION_MANIFEST.json").read_text(encoding="utf-8"))
    expected = {entry["path"] for entry in manifest["files"]}
    actual = {p.relative_to(output).as_posix() for p in output.rglob("*") if p.is_file()}
    if actual != expected | {"SUBMISSION_MANIFEST.json"}:
        raise ValueError("Staging inventory differs from its recorded manifest.")
    for entry in manifest["files"]:
        path = output / entry["path"]
        if path.stat().st_size != entry["bytes"] or checksum(path) != entry["sha256"]:
            raise ValueError(f"Staging hash mismatch for {entry['path']}")
    return manifest


def stage(root, output):
    if output.exists():
        raise FileExistsError("Choose a new output directory, or use --verify for an existing staging tree.")
    required = {"app.py", "README.md", "requirements-models.txt",
                "modelling/data/academic_history/manifest.json", "delivery/FINAL_RELEASE_STATUS.md",
                "delivery/AI2002_APEX_Final_Report.docx", "delivery/AI2002_APEX_Presentation.pptx"}
    paths = release_candidates(root)
    if not required <= {p.as_posix() for p in paths}:
        raise ValueError("A required submission file is missing.")
    output.mkdir(parents=True)
    inventory = []
    for relative in paths:
        dest = output / relative
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(root / relative, dest)
        inventory.append({"path": relative.as_posix(), "bytes": dest.stat().st_size, "sha256": checksum(dest)})
    manifest = {"schema": "apex-source-submission-v1",
                "git_base": subprocess.check_output(["git", "-C", str(root), "rev-parse", "HEAD"],
                                                    text=True).strip(),
                "generated_models_included": False, "raw_new_provider_captures_included": False,
                "files": inventory}
    (output / "SUBMISSION_MANIFEST.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return verify(output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--verify", action="store_true")
    args = parser.parse_args()
    manifest = verify(args.output) if args.verify else stage(ROOT, args.output)
    print(f"{args.output.resolve()}: {len(manifest['files'])} files, "
          f"{sum(f['bytes'] for f in manifest['files']):,} bytes verified.")


if __name__ == "__main__":
    main()
