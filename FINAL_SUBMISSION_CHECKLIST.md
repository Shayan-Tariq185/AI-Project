# Final Submission Checklist — Integrated AI2002 F1 Dashboard

**Integration branch:** `integration/final-ai2002` · **Base:** fetched `origin/dev` at `d067d55` · **Deadline supplied:** 6 December 2026

## Project state

- M1's APEX forecast, archive, lap demo, navigation/theme and Integration status remain present.
- M2's tracked 2024 handoffs, labels, raw-derived datasets, lineage, audit reports and collectors are integrated under `modelling/`.
- A separate **Experimental podium replay** loads a real sklearn RandomForestClassifier and supports historical and custom qualifying inputs.
- Production Contract v2 discovery/bridge remains separate and fail-closed. There is no approved production model or live race provider.
- The lap form remains explicitly a demo; no real-data LR fit or metrics are claimed.

## Data and real metrics

The experimental podium package contains **12 weekends, 239 driver rows, 36 FIA-corroborated podium positives**. Chronological whole-weekend partitions are 7 train / 2 validation / 3 test. Features are only qualifying position and explicit unclassified status. The rebuilt held-out result is **1.6667 correct top-three picks per race**, equal to the qualifying top-three baseline; average precision **0.7056**, Brier score **0.07864**. The experiment is retrospective, uncalibrated and not production-approved. The lap packet includes **2,116 quarantined candidate examples**; the evidence does not support real lap regression.

## Setup and rebuild on Windows

Python 3.11+ 64-bit, CPU only; from repository root:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements-models.txt
$cache = Join-Path $env:LOCALAPPDATA 'AI2002\FIA-2024'
& .\.venv\Scripts\python.exe modelling\prepare_fia_evidence.py `
  --index modelling\data\handoffs_2024\audit\fia_document_index.csv --cache $cache
& .\.venv\Scripts\python.exe modelling\development_podium.py --development-only `
  --packets modelling\data\handoffs_2024 --fia-cache $cache `
  --output-dir modelling\artifacts\development\podium_2024_qualifying
& .\.venv\Scripts\python.exe -m streamlit run app.py
```

The integration worktree was provisioned with a fresh pinned environment, downloaded 24 official FIA qualifying/race PDFs into a new Local AppData cache, verified each indexed digest, extracted the text, and successfully reran training. The saved model reload and prediction run offline after that build. It is unnecessary to have `m2-work`, the original ZIP, or a personal TEMP cache. For steps and user flow see README and `delivery/DEMO_WALKTHROUGH.md`.

## Checks recorded for this integration

- Integrated M1/dashboard suite: **48 passed, 22 subtests passed**.
- M3/M2 modelling suite: **156 passed** (see `FINAL_INTEGRATION_REPORT.md` for final fresh-environment rerun status).
- Development inference / production-gate tests: **12 passed**.
- M2 structural validator: **passed**.
- Experimental saved-model smoke: **passed**; held-out Great Britain picks 44, 63, 4; baseline 63, 44, 4; actual podium 1, 4, 44.
- New experimental Streamlit AppTests: **3 passed**, including held-out historical replay using the saved estimator, custom-order callback, and missing-artifact state.
- `git diff --check`: passed; details are in `FINAL_INTEGRATION_REPORT.md`.

## Remaining submission work

1. No point-in-time historical source publication/roster attestation or reviewer approval exists for Contract v2; do not deploy the experimental artifact as production.
2. Real LR remains untrained pending defensible historical lap feature/label provenance and validation.
3. No official course brief/rubric was present locally. Confirm required report export format, then convert the Markdown report and presentation outline to any required PDF/DOCX/slides.
4. Review this integration branch with the team; no commit, push or merge into `dev`/`main` was made.

## Five-minute presentation

Open the app → identify demo, experimental and production modes → show 7/2/3 race split and held-out metrics → replay a held-out GP → reveal actual podium only after predictions and compare with qualifying baseline → submit a hypothetical qualifying CSV → show the lap demo and explain its evidence limitation. Detailed cues are in `delivery/DEMO_WALKTHROUGH.md`.
