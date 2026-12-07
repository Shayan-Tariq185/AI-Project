# F1 Race Prediction and Analytics Dashboard

AI2002 semester project, built with Streamlit by a three-person team.

The APEX interface uses a racing-inspired dark theme, locally bundled Barlow Condensed / Space Grotesk / JetBrains Mono fonts, an original vector car illustration, compact readiness panels and unordered driver cards. It adapts to narrow screens and respects reduced-motion preferences. Typography works offline; the font licenses and source links are in `assets/fonts/`. Presentation components live in `f1_dashboard/ui.py`, with styling in `assets/theme.css`; prediction/data behavior is separate.

## Features

- **Podium prediction** (default) runs the fitted Post-qualifying and Post-grid Random Forests on historical 2023–2024 races with editable pre-race inputs and three unordered picks. It also supports manually prepared **Source-backed upcoming packet**, **User-entered RF scenario**, and **Public event ingestion** workflows.
- **Lap-time prediction** runs the trained Linear Regression to predict clean, dry practice-lap duration in seconds from circuit, compound, tyre age and track temperature, with held-out error context.
- **Forecast archive** stores timestamped prospective pre-race forecasts, supports official result comparison, and keeps the **fictional Sample Grand Prix** behind an explicit opt-in toggle.
- **About the models** explains both algorithms, held-out results and limitations. Archived Qatar sensitivity research and technical integration status are secondary expanders.

## Application scope

The default **Podium prediction → Historical race** screen and **Lap-time prediction** screen run the saved academic models. The sidebar contains only these two prediction tasks, **Forecast archive**, and **About the models**. Older synthetic prediction screens and the optional rank-only replay are no longer part of the application navigation. Their supporting modules remain available for regression checks and research.

These are retrospective 2023–2024 models with held-out evaluation, not proof of a forecast captured before a live race. Public provider capture remains request-driven. Genuine upcoming forecasts require verified event inputs and a pre-race save. The separate Contract v2 production integration remains unapproved; that does not disable academic inference.

The archive starts with actual saved records, or an honest empty state. Its fictional Sample Grand Prix and 2 / 3 comparison appear only when **Show fictional archive example** is checked. Forecasts persist locally under ignored `data/saved_forecasts/`; JSON downloads provide portable copies. Manual official-result packets and provider-reconciled records remain separate. Provider access may be unavailable or incomplete.

The dated Qatar sensitivity study remains a read-only research example under **About the models → Archived research**. Source timing limitations, uncalibrated RF scores and the lap model's restricted input support remain visible.

## Use a saved RF for an upcoming event

1. Open **Podium prediction → Source-backed upcoming packet**, select the stage and download the blank JSON packet. Fill it manually and paste the result. **User-entered RF scenario** uses the same model and feature checks without source review or prospective archiving. Use **Podium prediction → Historical race** for historical replays.
2. Use an official schedule, complete qualifying-entry or final-start roster, final normal qualifying classification, qualifying-session air/track temperatures and observed rainfall. Supply pace gaps in seconds, rainfall as 0/1, and keep rank/gap null together for unclassified drivers. Practice is optional. Supply its source entry if any practice feature is available. Include all drivers in the stage roster, including pit-lane starters. Add grid slot and binary pit-lane status only post-grid. Pit-lane rows have a null slot.
3. Each source entry records its HTTPS URL, latest observation time and publication time in UTC. Check these against the actual event documents. Every included source must be published by the cutoff, and inference and saving must occur before race start. A missing packet shows **Awaiting verified upcoming data**. The app validates the packet and timestamps mechanically. The operator checks authenticity and completeness.
4. Save before race start. The local snapshot records the full packet, picks, scores, creation time, stage and SHA-256 model identity. Later, in **Forecast archive**, paste the separate FIA or Formula 1 classification packet using the same race ID, start time and driver numbers. A comparison leaves the snapshot intact.

See the [event packet contract](docs/INTEGRATION.md#academic-event-packets) and [OpenF1 access documentation](https://openf1.org/docs/). Automatic live feeds, independently authenticated provenance and a real prospective event demonstration are pending.

## Public-provider evidence and result reconciliation

Choose **Podium prediction → Public event ingestion** to check Qatar or Abu Dhabi and request a stage explicitly. The adapter compares official Formula 1 schedule metadata with OpenF1 meeting/session IDs and Jolpica round/circuit/start data. It fetches FIA final document revisions and official classified tables for qualifying, grid and results. Series that lack a publisher timestamp remain marked capture-only. If authentication is required or evidence disagrees, the route explains the blocker.

```cmd
.venv\Scripts\python.exe -m f1_dashboard.event_cli status --event qatar
.venv\Scripts\python.exe -m f1_dashboard.event_cli forecast --event qatar --stage post_qualifying
.venv\Scripts\python.exe -m f1_dashboard.event_cli forecast --event qatar --stage post_grid
.venv\Scripts\python.exe -m f1_dashboard.event_cli reconcile --event qatar
.venv\Scripts\python.exe -m f1_dashboard.event_cli performance
```

Both call paths save only during the actual pre-race window and use the existing frozen estimator. Hash-linked local captures, forecasts and official result editions go under ignored `data/event_evidence/`. The Forecast archive shows the first eligible prediction per event/stage against the latest independently verified result edition. Manual and synthetic forecasts stay separate. The offline exercise `.venv\Scripts\python.exe -m delivery.retrospective_replay` is a static historical replay. [Evidence, access rules and runbook](docs/PUBLIC_EVENT_RELEASE.md).

## Historical academic results

Both richer podium forests use 46 completed weekends in 2023–2024. Each averaged **1.80/3** correct picks across 10 test races versus **1.70/3** for its matched rank-only RF and the applicable rank heuristics. Post-qualifying average precision and Brier were slightly worse than rank-only. The lap Linear Regression averaged **2.72 s MAE** on 983 repeat-circuit test laps versus **2.44 s** for a training-only circuit mean. The legacy marginal policy accepts 119/983 test laps. The current UI requires an observed circuit/compound/age combination and a temperature within that combination's 2023 range. It accepts 36/983, with MAE 1.439 s LR, 1.831 s circuit mean and 3.582 s global mean on those same rows. The 36-lap result characterizes three circuits only. [Frozen results](delivery/HELD_OUT_RESULTS.json) · [Supplemental comparisons, coverage and ablations](delivery/SUPPLEMENTAL_EVALUATION.json).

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
| M1 — Shayan | Streamlit interface, data/model integration, local demo |
| M2 — Mahrukh | OpenF1 practice, qualifying, weather, race results, laps and tire stints; Jolpica historical starting grids; FIA published final grid for upcoming races; driver/lap datasets |
| M3 — Ahmad | Separate podium and lap-time models, training/evaluation, saved artifacts, prediction functions, input/output contracts and metrics |

**[docs/INTEGRATION.md](docs/INTEGRATION.md)** specifies the proposed handoff, units, missingness, evaluation and forecast cutoff rules. The academic prediction screens use their documented stage-specific feature contracts.

| File | Purpose |
| --- | --- |
| `app.py` | Primary trained-model navigation (`Podium prediction`, `Lap-time prediction`, `Forecast archive`, `About the models`) and secondary research/status expanders |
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

This deliverable runs locally. A hosted demo would use the `app.py` entry point and `requirements.txt`. The experimental workspaces additionally need `requirements-models.txt` and the local academic artifact build. A hosted deployment would need persistent storage for the local evidence archive.

## Source-only submission

`delivery\setup_models.cmd` installs the pinned environment, rebuilds the three offline academic packages and checks prediction parity. Start the app from CMD with `.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1`, then open `http://127.0.0.1:8501`.

From the repository, `.venv\Scripts\python.exe delivery\prepare_submission.py delivery\submission-staging` creates a fresh source-only staging tree. Run the same command with `--verify` to check its file inventory. The [release manifest](delivery/SUBMISSION_MANIFEST.json) records the original package hashes. Course instructions and IDs still need confirmation before upload. [Final release status](delivery/FINAL_RELEASE_STATUS.md).
