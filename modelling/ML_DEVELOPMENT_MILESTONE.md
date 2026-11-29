# ML development milestone

**Branch** `m3-modelling`
**Project deadline** December 6, 2026.
**Delivery** Independent approved podium-stage training is implemented. The real qualifying draft was rejected by that path. No production model or artifact was produced.

## Approved podium training and artifacts

The existing `m3.train(data, grid_verified=False)` API and CLI invocation still train both stages. The API now accepts keyword-only `stage="post_qualifying"` or `stage="post_grid"`, also exposed as `--stage` in the CLI. Each explicit run validates the schema and the selected stage's hashed, approved M2 handoff before any fit or artifact write. Post-qualifying can run with no grid column, grid handoff or grid attestation. Post-grid still requires positive unique grid positions, explicit grid attestation and an approved grid handoff. Both modes retain the ten-race minimum, whole-weekend chronological 60/20/20 split, train-only preprocessing, existing evaluation metrics, stage metadata and saved-model inference parity check.

A single-stage run writes only its `<stage>.joblib`, `<stage>.json`, and `<stage>_evaluation.json` under `modelling/artifacts/v2/podium/`. The paired path still writes `evaluation.json` with both stages. An independent run preserves existing paired evaluation and sibling-stage files. Read the selected model's sidecar or stage evaluation for its latest metrics. The paired report is a snapshot of the last paired run.

Current history still has 12 weekends, 239 driver rows per stage and 36 positives. Six weekends have complete numeric grids. All three handoffs remain unapproved. Invoking the new trainer on the real post-qualifying draft returned the existing approval error. Matching contract, lineage, timestamps, labels and source hashes remain mandatory. Tests used synthetic approvals and temporary artifacts to verify both independent stages, CLI preflight, insufficient-race and wrong-stage rejection, and preservation of sibling files. [Trainer](m3.py) · [Focused tests](test_podium_stage_training.py)

### Pit-lane compatibility proposal

Preserve all seven documented pit-lane starters in the entrant and outcome evidence with null numeric slot. Recommend a separately versioned post-grid contract with `start_type` values `numbered_slot`, `pit_lane` and `unresolved`. Numbered slots require a positive unique integer. Pit-lane starts require null slot, raw evidence, and verified pre-race availability. Unresolved starts block that stage. Keep roster eligibility separate from the start type. Encode the pit-lane feature explicitly and handle structural nulls outside numeric grid imputation. Select grid-baseline drivers from verified numbered slots and report baseline coverage. This proposal requires new model metadata and adapter compatibility work. The v2 model and M1 currently require numeric slots for the full grid. No schema or M1 code was changed.

**Owner decision, pit lane:** Do you accept a versioned categorical pit-lane design, or should v2 remain numeric-only and use four more full-grid weekends?

**Owner decision, stage release:** Do you accept separate release of an approved post-qualifying artifact when its ten-weekend handoff passes, with grid forecasts unavailable until their own artifact and evidence pass? The paired workflow remains available.

## Lap admission audit and decision to withhold LR

The [read-only audit](lap_admission_audit.py) checked draft manifest digests, exact feature and separate label schemas, one-to-one keys, physical lap-key uniqueness and raw source hashes. Replayed all **1,900** retained laps against cached driver, circuit, stint and weather data. The replays used one practice session per weekend, exact driver/session/lap keys, one inclusive same-driver stint, reported compound and starting tyre age, and the latest same-session weather observation at or before lap start. All matched. No conflicting tied latest weather observations were found. Labels remained separate and matched the cached final lap durations. Computed finish, final stint endpoints and slow-lap flags are audit evidence and must stay outside model features.

| Candidate grouping | Weekends | Rows | Unseen circuit rows at evaluation |
| --- | --- | ---: | ---: |
| Train | Bahrain, Saudi Arabia, Australia, Japan | 760 | n/a |
| Validation | China, Monaco | 581 | 581 |
| Test | Canada, Spain | 559 | 559 |

The audit covers eight circuits and 21 distinct driver IDs. All validation/test drivers and compounds appear in the applicable preceding fitting pool. The retained scope has 1,159 SOFT, 572 MEDIUM and 169 HARD laps. The current circuit-specific LR rejects unseen circuits, so this split would score **zero validation and test rows**. Its same-circuit prior-lap and circuit-median baselines also have zero same-circuit support. Even a different estimator would face missing point-in-time evidence: all 1,900 retained examples lack verified stint and target availability, all 646 weather observations lack verified availability, all 27,508 draft feature lineage rows lack availability timestamps, and there are zero clean-lap attestations. An observation timestamp or calculated finish cannot establish when an input or target became available. I did not fit an historical LR or report historical MAE, RMSE, median absolute error, bias or R-squared. [Audit counts, provenance and examples](data/handoffs_2024/audit/lap_admission_diagnostics.json)

### A1, A2 and A3 proposals for explicit acceptance

- **A1 — completed tyre laps before start.** Match one session/driver stint with inclusive `lap_start ≤ target_lap ≤ lap_end`, then calculate `tyre_age_at_start + target_lap - lap_start`. Keep reused tyre age. Use the archived end only to audit membership. Require evidence of live tyre state, pit-out counting and stint assignment at the prediction cutoff. Australia `9483-1-3` matches stint row 8 with initial age 0, start lap 1 and target lap 3, yielding 2. Australia `9483-1-10` matches stint row 35 with initial age 8 and start lap 9, yielding 9. Resetting initial age would alter **743** retained rows. Adding the target lap would shift all **1,900**. [OpenF1 stint field definitions](https://openf1.org/docs/#stints)
- **A2 — available weather at lap start, at most 120 seconds old.** Use the latest observation from the same practice session whose observation and availability timestamps are both at or before lap start. Prefer the freshest eligible observation, reject conflicting ties and quarantine rows with no defensible eligible observation. Australia `9483-1-3` uses weather row 22 at 01:36:45.760 UTC, 8.836 seconds before start, with 26 °C track temperature. Publication remains unknown. A 30-second observation limit would remove **970** retained candidates. Limits of 60, 120 and 300 seconds remove none by observed age, but currently zero rows have verified weather availability. Recommend 120 seconds for the first reviewed version, consistent with the contract proposal and roughly one-minute sampling. [OpenF1 weather field definitions](https://openf1.org/docs/#weather)
- **A3 — documented clean normal-practice flying laps.** Use dry SOFT/MEDIUM/HARD only. Require a pre-end-signal lap start, valid timing and sectors, no pit-in/out or disqualifying flag/control overlap, and resolved deletions and reinstatements. An eligible lap can finish after the end signal if it began before that signal. Establish target publication after finish in separate label provenance. Australia `9483-1-27` started at 02:30:38.104 UTC after the 02:30:00 end signal and is one of **216** excluded starts. Among the 1,900 retained rows, a hard 107% cap would remove **1,001** and a 115% cap would remove **652**. Recommend using those flags for clean-lap review and coverage reporting. A blanket cap would change the prediction population and could reject valid slower flying laps. [Practice timing rules, FIA Sporting Regulations](https://www.fia.com/sites/default/files/fia_2024_formula_1_sporting_regulations_-_issue_6_-_2024-04-30_v2.pdf)

**Owner decision, A1:** Do you accept the completed-laps convention, including reused age and verified pit-out counting, with unknown availability quarantined?

**Owner decision, A2:** Do you accept 120 seconds, with confirmed source availability at lap start and quarantine for conflicts or missing publication evidence?

**Owner decision, A3:** Do you accept dry normal-practice flying laps and slow-lap review flags, or require an explicit pace cap and its corresponding restricted prediction population?

## Validation-only analysis of the prior RF diagnostic

The original rank experiment and its held-out result are preserved. Original split sizes were **7/2/3 weekends, 139/40/60 driver rows**. On the original holdout both the fixed RF and qualifying top-three selected the same three drivers for each race. The race outcomes show where qualifying alone was insufficient.

| Held-out race | RF / qualifying hits | Missed podium drivers |
| --- | ---: | --- |
| Britain | 2 / 2 | Verstappen |
| Belgium | 1 / 1 | Hamilton and Piastri |
| Singapore | 2 / 2 | Piastri |

The original test averaged **1.67 podium hits per race** for both methods, with zero exact sets. RF average precision was **0.7056** and Brier score was **0.0786** versus **0.1275** for the constant training prior.

The repeated training/validation diagnostic evaluated the fixed baseline, depth 2, minimum leaf 6, and removing the explicit unclassified feature. Each fit used the original seven training weekends. Variants were evaluated on Spain and Austria only. No test scoring or model selection was performed in the sensitivity run.

| Development variant | Train hits/race, in-sample | Validation hits/race | Validation AP | Validation Brier |
| --- | ---: | ---: | ---: | ---: |
| Fixed depth 4, leaf 3 | 2.29 | 1.50 | 0.4833 | 0.08510 |
| Shallower depth 2 | 2.14 | 2.00 | 0.5181 | 0.08061 |
| Larger leaf 6 | 1.86 | 2.00 | 0.5645 | 0.08703 |
| Rank-only ablation | 2.29 | 1.50 | 0.4833 | 0.08994 |

The fixed model's train-to-validation drop is consistent with overfitting, but venue variation and two validation weekends prevent a strong conclusion. Shallower depth improved Brier and larger leaves improved AP. Both tied the qualifying baseline on picks in validation. Validation contains no unclassified drivers, so the feature ablation cannot establish utility for that subgroup. The evidence does not justify changing production parameters or treating provisional pace or weather as available features. Repeat the comparison with more independently reviewed weekends. [Original held-out metrics](data/handoffs_2024/audit/development_qualifying_metrics.json) · [Validation sensitivity](data/handoffs_2024/audit/development_rf_validation_sensitivity.json)

## M1 integration and next steps

1. Obtain approval and field availability for the exact post-qualifying feature set on at least ten weekends. Join the approved features and separate labels on `race_id, driver_number`, and add `race_date` from the manifest's UTC race starts. From `modelling/` in the pinned environment:

   ```powershell
   python m3.py reviewed_qualifying_workflow.csv --stage post_qualifying --post-qualifying-handoff reviewed/qualifying/handoff.json
   ```

   For an independently approved v2 numeric grid use `--stage post_grid --grid-verified --post-grid-handoff reviewed/grid/handoff.json` and the exact grid workflow. For legacy paired training omit `--stage` and pass both approved handoffs and `--grid-verified`.
2. Require at least five approved lap groups, then collect repeated circuits across chronological windows so the model and its same-circuit baseline have evaluated coverage. An explicitly reviewed cross-circuit model would be a different experiment and artifact. Only then run the existing historical LR API with the reviewed feature and target frames and matching handoff. Keep LR outputs under `modelling/artifacts/v2/lap_time/`.
   For approved lap evidence, run from `modelling/` with the pinned dependencies:

   ```python
   import pandas as pd
   from lap_model import train_lap_model

   features = pd.read_csv("reviewed/lap/lap_features.csv")
   labels = pd.read_csv("reviewed/lap/lap_labels.csv")
   features.attrs.update(mode="historical", m2_handoff_path="reviewed/lap/handoff.json")
   evaluation = train_lap_model(features, labels)
   ```

   Publish `linear_regression.joblib` with its `linear_regression.json` sidecar and `evaluation.json`. For podium publish the chosen stage's joblib, metadata sidecar and matching evaluation report. The service reads trusted local model artifacts and approves prediction inputs via the matching handoff or scenario context.

3. Keep the Streamlit demo enabled until approved real artifacts and forecast contexts are available. Use the pinned interpreter and add the repository root and `modelling/` to its import path. Verify the stage joblib and sidecar through the existing public predictor with a reviewed `PodiumContext`, exact driver map, cutoff, and forecast-stage evidence. For laps use `LapContext` with reviewed circuit identity, explicit mode and scenario provenance when applicable. Check model/evidence versions, saved-model parity, unsupported inputs, and failure behavior before enabling the real stage. Do not substitute a demo forecast when approved inference fails. [Existing adapter API and context requirements](INTEGRATION_ADAPTER.md)

## Reproduction and verification

From the repository root with the modelling interpreter:

```powershell
python modelling/lap_admission_audit.py --package modelling/data/lap --source D:\AI_Project\m2-work\AI-Project\modelling
python modelling/rf_validation_sensitivity.py --development-only --packets modelling/data/handoffs_2024 --fia-cache "$env:TEMP/ai2002-fia-2024-index"
python modelling/verify_m2.py
python -m pytest -q modelling
git diff --check
```

M1 passed 22 tests and 20 subtests using local Streamlit 1.58.0 and the Windows scratch-directory ACL workaround in the test process. The full modelling suite passed 174 tests. M2 structural verification and 63 focused stage, evidence and adapter tests passed. The historical lap-template snapshot validator passed at the beginning of this milestone. Its final historical-pin check intentionally reports the authorized `m3.py` change. A direct digest comparison verified that the other 29 protected files still match their original baseline. The historical manifest and release gates were preserved. The actual qualifying draft was rejected, and no real production artifact was generated.
