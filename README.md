# F1 Race Prediction and Analytics Dashboard

AI2002 semester project, built with Streamlit by a three-person team.

The APEX interface uses a racing-inspired dark theme, locally bundled Barlow Condensed / Space Grotesk / JetBrains Mono fonts, an original vector car illustration, compact readiness panels and unordered driver cards. It adapts to narrow screens and respects reduced-motion preferences. Typography works offline; the font licenses and source links are in `assets/fonts/`. Presentation components live in `f1_dashboard/ui.py`, with styling in `assets/theme.css`; prediction/data behavior is separate.

## Features

- **Experimental podium stages** runs fitted Random Forests with editable historical inputs and three unordered picks. The post-grid stage adds official grid slots and explicit pit-lane status.
- **Experimental lap regression** predicts a clean dry practice lap in seconds from circuit, compound, tyre age and track temperature. The page shows held-out error context.
- **Podium forecast**, **Forecast archive** and **Lap-time estimator** retain the demo scenarios, snapshot workflow and illustrative lap formula.

## Prototype status

**The forecast, archive and lap estimator remain demo-only; no live race feed or approved production model is connected.** A separate **Experimental podium replay** runs the real saved development RandomForestClassifier on historical qualifying-rank inputs. It is clearly marked retrospective and unverified for production. The selector uses a small static calendar snapshot checked on **13 November 2026**: Las Vegas, Qatar and Abu Dhabi. Dates/start times come from the [official calendar](https://www.formula1.com/en/racing/2026) and [official local start times](https://www.formula1.com/en/latest/article/official-grand-prix-start-times-for-2026-f1-season-confirmed.2UgPfArqH76tzlOYh21jSG). Race dates are venue-local; timestamps are UTC. Refresh this fixture before a later demo. It is not a full/live calendar.

The forecast page starts at **Awaiting qualifying data.** Change **Demo readiness scenario** to demonstrate qualifying-ready, official-grid-ready or missing-weather states. These scenarios do not report actual readiness. Practice is optional. An illustrative heuristic selects three drivers; no calibrated probabilities or predicted finishing positions are produced. Equal-sized cards display names alphabetically, never P1/P2/P3.

The archive includes a **fictional Sample Grand Prix**, fictional result and a **2 / 3** match example. New saves remain pending until a matching result is supplied. Snapshots persist across local app restarts under ignored `data/saved_forecasts/`; download JSON for a portable copy. Hosted local storage may be ephemeral and must be replaced with durable shared storage for deployment. No official result ingestion or scheduler exists yet. The lap formula has no measured test error; the UI says so.

M3's modelling code and `integration_adapter.py` are included under `modelling/`. **Integration status** retains the fail-closed production bridge. The academic models have separate schemas, artifacts and pages. See [M3 handoff](docs/M3_HANDOFF.md) and [academic feature contracts](modelling/HISTORICAL_EXPERIMENTS.md).

## Historical academic results

Both richer podium forests use 46 completed weekends in 2023–2024. Each averaged **1.80/3** correct picks across 10 test races versus **1.70/3** for its matched rank-only RF and the applicable rank heuristics. Post-qualifying average precision and Brier were slightly worse than rank-only. The lap Linear Regression averaged **2.72 s MAE** on 983 repeat-circuit test laps versus **2.44 s** for a training-only circuit mean. These retrospective scores are reported with scope, split and coverage in the [final acceptance record](delivery/FINAL_TWO_MODEL_ACCEPTANCE.md).

## Original rank-only replay

The separately preserved 12-weekend 2024 benchmark uses qualifying position and an unclassified indicator. It averaged **1.6667 correct picks per race** on its own three test races, equal to qualifying top three, with average precision **0.7056** and Brier **0.07864**. Its test races and training cohort differ from the matched rank-only comparison above.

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

Run in the repository folder. This sequence was verified with 64-bit CPython 3.14 on Windows. The checked-in historical snapshot allows academic model rebuilding without source downloads.

```powershell
py -3.14 -m venv .venv
$python = ".\.venv\Scripts\python.exe"
& $python -m pip install -r requirements-models.txt
& $python -m modelling.historical_experiments
& $python -m modelling.historical_experiments --verify
& $python -m streamlit run app.py
```

An environment created with `uv venv` can use `uv pip install --python $python -r requirements-models.txt` in place of the pip line. Open **http://localhost:8501** if needed. Stop with **Ctrl+C**.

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
| `app.py` | Forecast/archive/lap demos, Integration status and three experimental workspaces |
| `f1_dashboard/ui.py`, `assets/` | Shared UI components, theme, original illustration and local fonts/licenses |
| `f1_dashboard/demo.py` | Replaceable calendar, synthetic inputs and archive/result fixtures |
| `f1_dashboard/predictions.py` | Replaceable demo prediction functions |
| `f1_dashboard/contracts.py` | Typed inputs, readiness, input/cutoff validation and comparison |
| `f1_dashboard/archive.py` | Immutable local JSON snapshots |
| `f1_dashboard/m3_bridge.py`, `f1_dashboard/model_worker.py` | Optional isolated M3 inference boundary, with explicit failures |
| `f1_dashboard/experimental_page.py`, `f1_dashboard/development_inference.py` | Historical development RF replay/custom inference, isolated from production artifacts |
| `f1_dashboard/historical_page.py` | Saved-model inference for both richer podium stages and the historical lap regression |
| `modelling/historical_experiments.py` | Academic feature-to-artifact build, evaluation and reload verification |
| `docs/M3_HANDOFF.md` | Current M3 compatibility, setup and team integration sequence |
| `tests/` | Forecast integrity, storage and Streamlit flow checks |

## Branch workflow

**member branches → dev → main**

- `m1-streamlit`: Shayan's UI/integration work; open PRs against `dev`.
- `dev`: team integration and combined testing.
- `main`: final tested project; the team merges `dev` after validation.

Each member uses their own branch. Shayan runs all Git/GitHub commands. Review specific files before staging; exclude environments, runtime snapshots, secrets and unrelated files. The unrelated local `ghghg` file is untouched.

## Deployment handoff

This deliverable runs locally. A hosted demo would use the `app.py` entry point and `requirements.txt`. The experimental workspaces additionally need `requirements-models.txt` and the local academic artifact build. Durable archive storage and a live provider would be separate deployment work.
