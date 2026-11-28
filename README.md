# F1 Race Prediction and Analytics Dashboard

AI2002 semester project, built with Streamlit by a three-person team.

The APEX interface uses a racing-inspired dark theme, locally bundled Barlow Condensed / Space Grotesk / JetBrains Mono fonts, an original vector car illustration, compact readiness panels and unordered driver cards. It adapts to narrow screens and respects reduced-motion preferences. Typography works offline; the font licenses and source links are in `assets/fonts/`. Presentation components live in `f1_dashboard/ui.py`, with styling in `assets/theme.css`; prediction/data behavior is separate.

## Features

- **Podium forecast:** choose a real upcoming Grand Prix, inspect readiness, then see three unordered podium picks after qualifying. Use qualifying pace, available practice pace and qualifying-session weather. The FIA final starting grid enables an updated forecast. Preserve timestamped pre-race snapshots and compare against the actual podium by set overlap (0–3 matches).
- **Lap-time estimator:** a separate model estimates clean lap time in seconds from circuit, tire compound, tire age in laps and track temperature in °C. Show held-out test error in seconds once available.

## Prototype status

**The forecast, archive and lap estimator remain demo-only; no live race feed or approved production model is connected.** A separate **Experimental podium replay** runs the real saved development RandomForestClassifier on historical qualifying-rank inputs. It is clearly marked retrospective and unverified for production. The selector uses a small static calendar snapshot checked on **13 November 2026**: Las Vegas, Qatar and Abu Dhabi. Dates/start times come from the [official calendar](https://www.formula1.com/en/racing/2026) and [official local start times](https://www.formula1.com/en/latest/article/official-grand-prix-start-times-for-2026-f1-season-confirmed.2UgPfArqH76tzlOYh21jSG). Race dates are venue-local; timestamps are UTC. Refresh this fixture before a later demo. It is not a full/live calendar.

The forecast page starts at **Awaiting qualifying data.** Change **Demo readiness scenario** to demonstrate qualifying-ready, official-grid-ready or missing-weather states. These scenarios do not report actual readiness. Practice is optional. An illustrative heuristic selects three drivers; no calibrated probabilities or predicted finishing positions are produced. Equal-sized cards display names alphabetically, never P1/P2/P3.

The archive includes a **fictional Sample Grand Prix**, fictional result and a **2 / 3** match example. New saves remain pending until a matching result is supplied. Snapshots persist across local app restarts under ignored `data/saved_forecasts/`; download JSON for a portable copy. Hosted local storage may be ephemeral and must be replaced with durable shared storage for deployment. No official result ingestion or scheduler exists yet. The lap formula has no measured test error; the UI says so.

M3's modelling code and `integration_adapter.py` are included under `modelling/`. **Integration status** retains M1's production handoff view; the production bridge remains fail-closed. The experimental historical page is independent of that bridge and never falls back to demo/production output. M3's current lap model also requires driver context, which is not supplied by the existing four-input demo form. See [docs/M3_HANDOFF.md](docs/M3_HANDOFF.md) for adapter details.

## Experimental historical podium model

The experimental Random Forest uses 12 2024 race weekends (239 driver rows, 36 podium labels), with only qualifying position and an explicit unclassified indicator as features. Its chronological whole-race split is 7/2/3 train/validation/test. The previously measured held-out score is **1.6667 correct podium picks per race**, equal to the qualifying top-three baseline; average precision is **0.7056** and Brier score **0.07864**. It is retrospective, not production-approved, not a live forecast, and does not demonstrate improvement. The 2,116 real lap candidates remain quarantined; the lap form continues to show an illustrative demo formula, not a fitted regression model.

After the shared project environment is installed, rebuild the development artifact from tracked source tables and official FIA PDFs whose SHA-256 digests are in the tracked index. The cache lives outside the checkout in Local AppData. First download needs public FIA network access; verified cached PDFs can be reused offline.

```powershell
$repo = (Get-Location).Path
$python = Join-Path $repo '.venv\Scripts\python.exe'
$cache = Join-Path $env:LOCALAPPDATA 'AI2002\FIA-2024'
& $python modelling\prepare_fia_evidence.py `
  --index modelling\data\handoffs_2024\audit\fia_document_index.csv --cache $cache
& $python modelling\development_podium.py --development-only `
  --packets modelling\data\handoffs_2024 --fia-cache $cache `
  --output-dir modelling\artifacts\development\podium_2024_qualifying
```

This writes only to the ignored development artifact namespace. It does not approve or populate Contract v2 production artifacts.

## Windows setup and launch

Run in the repository folder. Python 3.11+ is required (64-bit). Create one environment for Streamlit, M3 and tests:

```powershell
py -3.12 -m venv .venv
& ".\.venv\Scripts\python.exe" -m pip install --upgrade pip
& ".\.venv\Scripts\python.exe" -m pip install -r requirements-models.txt
& ".\.venv\Scripts\python.exe" -m streamlit run app.py
```

If `py -3.12` is unavailable, use another installed Python 3.11+ interpreter. Activation is unnecessary; no execution-policy change is needed. Open **http://localhost:8501** if the browser does not open. Stop with **Ctrl+C**.

After setup, launch with:

```powershell
& ".\.venv\Scripts\python.exe" -m streamlit run app.py
```

Behavior checks:

```powershell
& ".\.venv\Scripts\python.exe" -m unittest discover -s tests -v
& ".\.venv\Scripts\python.exe" -m pytest -q modelling
& ".\.venv\Scripts\python.exe" -m pytest -q -p no:cacheprovider tests
& ".\.venv\Scripts\python.exe" modelling\verify_m2.py
```

## Team ownership

| Member | Ownership |
| --- | --- |
| M1 — Shayan | Streamlit interface, data/model integration, deployment, live demo |
| M2 | OpenF1 practice, qualifying, weather, race results, laps and tire stints; Jolpica historical starting grids; FIA published final grid for upcoming races; driver/lap datasets |
| M3 | Separate podium and lap-time models, training/evaluation, saved artifacts, prediction functions, input/output contracts and metrics |

**[docs/INTEGRATION.md](docs/INTEGRATION.md)** specifies the proposed handoff, units, missingness, evaluation and forecast cutoff rules. Agree on exact feature definitions before replacing demo adapters.

| File | Purpose |
| --- | --- |
| `app.py` | M1 forecast/archive/lap/Integration status screens plus the independent experimental replay route |
| `f1_dashboard/ui.py`, `assets/` | Shared UI components, theme, original illustration and local fonts/licenses |
| `f1_dashboard/demo.py` | Replaceable calendar, synthetic inputs and archive/result fixtures |
| `f1_dashboard/predictions.py` | Replaceable demo prediction functions |
| `f1_dashboard/contracts.py` | Typed inputs, readiness, input/cutoff validation and comparison |
| `f1_dashboard/archive.py` | Immutable local JSON snapshots |
| `f1_dashboard/m3_bridge.py`, `f1_dashboard/model_worker.py` | Optional isolated M3 inference boundary, with explicit failures |
| `f1_dashboard/experimental_page.py`, `f1_dashboard/development_inference.py` | Historical development RF replay/custom inference, isolated from production artifacts |
| `docs/M3_HANDOFF.md` | Current M3 compatibility, setup and team integration sequence |
| `tests/` | Forecast integrity, storage and Streamlit flow checks |

## Branch workflow

**member branches → dev → main**

- `m1-streamlit`: Shayan's UI/integration work; open PRs against `dev`.
- `dev`: team integration and combined testing.
- `main`: final tested project; the team merges `dev` after validation.

Each member uses their own branch. Shayan runs all Git/GitHub commands. Review specific files before staging; exclude environments, runtime snapshots, secrets and unrelated files. The unrelated local `ghghg` file is untouched.

## Deployment handoff

After team testing, use a Streamlit-compatible Python host with entry point `app.py` and dependencies from `requirements.txt`. The demo needs no credentials. Future live credentials belong in environment variables or Streamlit secrets. Confirm durable writable archive storage before shared use. This deliverable runs locally; nothing has been deployed.
