# Experimental working dashboard milestone

**Branch:** `m3-modelling`
**Mode delivered:** historical DEVELOPMENT/EXPERIMENTAL inference
**Production status:** Contract v2 remains blocked and fail-closed.

## 1. Experimental artifact

The existing FIA-checked rank-only experiment now optionally persists a separate package at:

```text
modelling/artifacts/development/podium_2024_qualifying/
```

The package contains `qualifying_rank_rf.joblib`, `metadata.json`, `evaluation.json`, `replay_features.csv`, `replay_labels.csv`, and `heldout_predictions.csv`. It is explicitly marked `EXPERIMENTAL_DEVELOPMENT_ONLY`, `production_approved: false`, with model version `development-qualifying-rank-rf-d089f76597b4bb2e` for this run. SHA-256 entries cover the package files. Metadata records the source handoff hash, FIA PDF/layout-text URLs and hashes, feature list, parameters, race partitions, held-out boundary, evaluation and limitations.

This is an actual `sklearn.ensemble.RandomForestClassifier` (200 trees, depth 4, minimum leaf 3, seed 42, one worker). Its only features are `qualifying_position` and a binary `unclassified` indicator. An unclassified driver's numeric rank is encoded as 0 only alongside the explicit indicator; no grid, race result, finishing position, practice/weather feature or target enters model input. Practice and weather values are not imputed or used. The artifact is only written under `artifacts/development/`; it is physically separate from M3's `artifacts/v2/podium/` production discovery path.

The replay copies qualifying features and labels into separate hashed files. At load time the application checks the manifest hashes, source handoff and source CSV hashes, exact row alignment, 239-row/12-race coverage, exactly three labels per weekend, artifact class/schema and fitted `RandomForestClassifier`. No M2 extracted ZIP or temporary FIA cache is needed to run the app; the project-local source packet under `modelling/data/handoffs_2024/` is used to verify replay tables. Those source files are currently part of the preserved, uncommitted working tree, so include them when packaging this workspace. FIA archive PDFs/text cache is needed only to reproduce/retrain the experiment.

## 2. Reproduction and actual evaluation

From the modelling directory, using the project environment and the existing FIA archive cache:

```powershell
cd D:\AI_Project\AI-Project\modelling
$fia = Join-Path $env:TEMP 'ai2002-fia-2024-index'
.\.venv\Scripts\python.exe -B development_podium.py `
  --development-only `
  --packets data\handoffs_2024 `
  --fia-cache $fia `
  --output-dir artifacts\development\podium_2024_qualifying
```

The command rechecks FIA qualifying classifications/rosters and FIA final podium labels against the source feature/label tables, then applies the existing chronological whole-weekend split. It fails if FIA source hashes or the checked-in tables differ. The output directory is constrained to the dedicated development namespace. The test races are excluded from fitting; the fixed model is fit on the seven train weekends to score validation, then refit on train plus validation before the final test evaluation. No hyperparameter search was performed.

| Partition | Weekends | Rows | RF mean correct picks/race | Qualifying top-three baseline | AP | Brier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Validation | 2 | 40 | 1.50 / 3 | 2.00 / 3 | 0.4833 | 0.08510 |
| Held-out test | 3 | 60 | 1.6667 / 3 | 1.6667 / 3 | 0.7056 | 0.07864 |

The held-out RF and qualifying baseline each had zero exact 3/3 weekends. Constant-prior held-out Brier was 0.12750. The prior **1.67 picks/race** development result is reproduced; this experiment does not demonstrate superiority over the qualifying baseline. Per-race held-out results:

| Weekend | RF picks | Qualifying baseline | FIA podium | RF hits | Baseline hits |
| --- | --- | --- | --- | ---: | ---: |
| Great Britain | 44, 63, 4 | 63, 44, 4 | 1, 4, 44 | 2 | 2 |
| Belgium | 16, 1, 11 | 1, 16, 11 | 16, 44, 81 | 1 | 1 |
| Singapore | 1, 4, 44 | 4, 1, 44 | 1, 4, 81 | 2 | 2 |

## 3. Saved-model parity and Streamlit flow

During export, the saved joblib was reloaded and its `predict_proba` output compared with the in-memory fitted model on all **60 held-out driver rows** at zero absolute/relative tolerance. The export also verifies saved held-out picks against the original evaluator's per-race picks. The fresh-process smoke command succeeded:

```powershell
cd D:\AI_Project\AI-Project
modelling\.venv\Scripts\python.exe -B -m f1_dashboard.development_inference --smoke
```

It loaded the saved estimator and source-checked replay files, then predicted the held-out Great Britain race: RF picks **44, 63, 4**; qualifying baseline **63, 44, 4**; actual FIA podium **1, 4, 44**. The smoke output labels this `DEVELOPMENT ONLY - HISTORICAL TEST REPLAY`.

Run Streamlit with:

```powershell
cd D:\AI_Project\AI-Project
modelling\.venv\Scripts\python.exe -m streamlit run app.py
```

Then choose **Experimental historical replay** in the sidebar:

1. The page shows the non-production warning, model version, limited feature list, the 7/2/3 split, held-out metrics and qualifying baseline.
2. Select **Historical 2024 race** and choose a weekend. The page labels test races `HELD-OUT TEST`; train/validation races are labelled non-held-out because the final saved model was fit on them. Click **Run experimental historical prediction** to run the saved sklearn model and view probability-ranked drivers. For a test weekend, actual podium/baseline comparison is shown separately after prediction.
3. Or select **Enter qualifying order** and submit CSV with header `driver_number,driver_name,qualifying_position`. Numbers/names and classified ranks must be unique; ranks must be positive integers; a blank rank explicitly marks an unclassified driver. At least three numeric ranks are required. The model generates the probabilities and three picks. This custom path cannot independently verify that the submitted list is the complete eligible roster; it is a hypothetical research input, not a forecast with an attested cutoff.

The page reports missing/corrupt artifacts as errors and never falls back to demo or production predictions. Existing demo forecast/archive/lap pages remain. The approved-production bridge still checks only approved v2 artifacts and contexts; this experimental loader never searches or writes to that path. The experiment is not sent through the M3 Contract v2 adapter because its schema and evidence status are intentionally not Contract v2 approved. Existing production adapter/model tests remain in the suite.

The existing lap estimator remains demo-only. Real LR fitting still needs reviewed point-in-time weather/stint/target availability, clean dry-practice eligibility, labels and whole-weekend handoffs; no lap model was trained here.

## 4. Files changed in this milestone

- `modelling/development_podium.py` - optional persisted experiment export, manifest/hashes, reload parity, held-out-pick parity, and development-only output-path guard. Default metrics-only behavior remains available.
- `f1_dashboard/development_inference.py` - separate artifact loader, input validation, sklearn scoring, historical replay and fresh-process smoke CLI.
- `app.py` - one separate experimental workspace and explicit mode disclosures; previous demo and production bridge remain distinct.
- `tests/test_development_inference.py`, `tests/test_app.py`, `modelling/test_development_podium.py` - schema, invalid-rank, real estimator, UI wiring, missing-artifact and namespace guard coverage.
- Local generated artifact package under `modelling/artifacts/development/podium_2024_qualifying/` (ignored by Git; recreate with the command above).
- `modelling/EXPERIMENTAL_WORKING_APP_REPORT.md` - this report.

## 5. Verification run

Tests run after the implementation:

- `modelling/.venv/Scripts/python.exe -B -m pytest -q`: **156 passed**; includes M3 model, adapter, evidence and synthetic artifact tests.
- From repository root, `modelling/.venv/Scripts/python.exe -B -m pytest -q -p no:cacheprovider tests`: **36 passed, 20 subtests passed**; includes the Streamlit experimental custom-order path using a test-only sklearn model.
- From `modelling/`, `.venv\Scripts\python.exe -B -m pytest -q test_development_podium.py`: **3 passed**.
- `modelling/.venv/Scripts/python.exe -B verify_m2.py`: **passed**.
- Fresh-process experimental artifact smoke: **passed**.
- Streamlit `AppTest` against the saved artifact: **0 app exceptions**, 20 Belgian GP input rows displayed and three model-generated picks returned. A second AppTest exercised custom CSV entry using a test-only fitted sklearn forest.
- `git diff --check`: run after report generation.

No production RF/LR artifact was written or approved. The historical model output remains a small, retrospective experiment with unverified cutoff/roster availability, uncalibrated probabilities and a test result no better than the qualifying baseline. University submission still requires a genuinely approved >=10-weekend post-qualifying handoff and release evaluation for production podium inference; lap-model provenance/approval; and a live cutoff/roster context provider before the app can claim real upcoming-race forecasting.
