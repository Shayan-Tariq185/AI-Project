# Academic history v1

`python -m modelling.historical_experiments` verifies the checked-in snapshot and builds three sklearn pipelines under `modelling/artifacts/academic_v1/`. `--output PATH` supports an independent build. Run `--verify` in a separate Python process to compare saved predictions on validation and test. The Windows setup is in the [project README](../README.md).

The cache contains 46 completed 2023–2024 races. It preserves F1Archive HTTP response bodies verbatim, their source URL, retrieval UTC and SHA-256. Official Formula 1 starting-grid records preserve the exact table fragment and extracted notes, with the full HTTP response digest for provenance. The checked-in manifest verifies the compressed files and grid decisions. Re-fetching is optional via `python modelling/collect_historical_experiments.py --output NEW_DIR`. Remote archives may change. The checked-in snapshot defines this experiment. Access was tested against OpenF1 and official live timing, both of which returned HTTP 401. [F1Archive API](https://f1archive.org/api/docs) · [OpenF1 API](https://openf1.org/docs/)

## Podium stages

| Field | Meaning and stage |
|---|---|
| `race_id`, `race_start_utc`, `driver_number`, `driver_name` | Identity, ordering and UI only. Driver numbers are scoped to a weekend. |
| `qualifying_position`, `qualifying_gap_seconds` | Archived normal qualifying classification and minimum valid Q1/Q2/Q3 time minus the fastest across that session in seconds. No valid time or disqualified means missing. |
| `practice_gap_seconds` | Best eligible lap in the final normal practice before qualifying, relative to the fastest eligible lap in the same session. Practice-only drivers can set the reference. |
| `qualifying_air_temp_c`, `qualifying_track_temp_c`, `qualifying_rainfall` | Qualifying weather median temperatures and whether any recorded sample indicated rain. Window runs from scheduled start or later opening signal through the last recorded track chequered flag, with scheduled end fallback, before race start. |
| `practice_air_temp_c`, `practice_track_temp_c`, `practice_rainfall` | Equivalent practice weather summary in the conservatively bounded completed practice. |
| `grid_position`, `pit_lane` | Post-grid only. Official Formula 1 starting-grid table and explicit named pit-lane notes. Pit-lane starters have a null numeric slot and a separate flag. Documented withdrawals drop from the post-grid roster. |
| `podium` | Binary target from archived Grand Prix classification. Stored separately from inference inputs. |

Before qualifying, only completed practice data from these inputs could be available. This schema has no pre-qualifying estimator. Post-qualifying assumes the normal qualifying classification including known disqualifications has settled. Post-grid assumes the archived grid and explicit start dispositions are known. The experiment has no document-publication cutoff attestations. The race result endpoint contributes only the three target identities. It contributes no classifier features, including grid.

Train-only median imputation adds indicators for columns with missing training values. There are 12 missing qualifying ranks and gaps and 43 missing practice gaps in either stage. Post-grid has 34 non-slot pit starts. Weather is present in every weekend in the snapshot. Train 22 weekends from 2023, validate on 14 2024 races through Belgium, and test on the final 10. Validation selects by hits/race, then average precision and Brier. Each saved 300-tree RF remains fitted on train. The comparator refits a rank-only RF on the same stage roster and split. The legacy 12-race rank-only path has its own independent protocol.

## Practice-lap regression

| Field | Meaning |
|---|---|
| `circuit`, `compound` | Archived circuit label covering the repeated 2023–2024 configuration, and dry SOFT/MEDIUM/HARD compound. Circuit, session and driver scopes remain distinct. |
| `tyre_age_laps` | Archived lap-index age, corroborated by the same-compound previous lap with age one less and no intervening pit entry/exit on the target. Retains prior laps on reused sets. Elapsed laps follow the original OpenF1 example convention (Bahrain Verstappen lap 2 age 1, lap 3 age 2). |
| `track_temperature_c` | Latest distinct weather sample at or before lap start on the same stream time axis. Samples must be dry, usable and at most 300 seconds old. |
| `duration_s` | Target only. Archive lap duration converted from nanoseconds to seconds. |

Eligibility requires unique positive lap keys beyond the opening lap, recorded start/end within the practice boundary, three positive sectors, accurate timing flag, clear-track status, no pit entry/exit, no archived deletion flag or matched deletion message, adjacent same-compound age evidence, and fresh dry weather. This conservatively excludes laps finishing after the cap even if started before the flag. Stint state is corroborated from adjacent timed records. No tyre-set serial or source publication timestamps are available. The historical target is a pace cohort. The 107% session reference flags 2,927 slow candidates for review and excludes them from training and scoring. The reference and excluded targets are never inputs or baselines.

The original M2 snapshot records 2,116 candidates and 216 session-boundary exceptions, leaving 1,900 in the earlier candidate cohort. It stays under its original production quarantine. The academic cache independently yields 7,053 eligible timing and input records across 40 weekends before the pace filter. Train/validation/test contain 1,928/1,215/983 laps on 19/12/9 weekends. Training one-hot encodes circuit and compound and scales numeric features. Validation selects linear versus quadratic age basis on repeat circuits. The LinearRegression estimator learns only from 2023. Validation has 344 unseen-circuit laps across Montreal, Shanghai and Imola, reported separately with a training-global-mean baseline. The test has nine repeated circuits. The former UI used marginal circuit ranges. The current UI uses an observed circuit/compound/integer-age combination and an inclusive temperature range based only on training rows for that exact combination. Interpolation inside that range remains allowed. The support restriction is feature-only and does not use the completed lap target. Validation and test cohorts are scored read-only with the shared `lap_rejection_reasons` function. The supplemental JSON distinguishes all repeat-circuit rows, the legacy bounds and joint UI subset, including rejection reasons and equal-row LR/circuit/global MAE and RMSE.

### Rebuilding the lap estimator across machines

The release used Windows CPython 3.14.7. Use `requirements-models.txt` for the
model environment. The lock includes NumPy 2.3.5, SciPy 1.18.1, scikit-learn 1.8.0,
pandas 2.3.3, joblib 1.5.3 and threadpoolctl 3.8.0. The release metadata records the
model package versions. To capture the CPU kernels and thread counts for a
specific run, use the same Python interpreter as the rebuild:

```sh
python -c "import platform, zlib, numpy, scipy, sklearn, threadpoolctl; print(platform.python_version(), zlib.ZLIB_RUNTIME_VERSION); print(threadpoolctl.threadpool_info())"
```

Both lap candidates use sparse SciPy LSQR through scikit-learn's LinearRegression
with its pinned solver tolerance of `1e-6`. With the same 1,928 training rows and
the same transformed matrix, switching the pinned OpenBLAS wheels from the
Haswell to the Sandybridge kernel reproduced a maximum held-out lap prediction
shift of 0.607 microseconds. Limiting the Haswell run to one BLAS thread still
matched the release. CPU kernel selection can affect LSQR's floating-point
iterations even with fixed package versions. Joblib's compressed bytes can also
vary with zlib. The default WSL rebuild produced the same decompressed lap
estimator as the original Windows build and a different compressed SHA-256.

The frozen-results test permits 2 microseconds of absolute drift for rebuilt
LR time metrics and `2e-5` for R². MAE, RMSE, median absolute error, bias and
the absolute-error quantile can each shift by at most the largest pointwise
prediction shift. For R², a prediction shift of at most `d` bounds the change
by `(2*d*sum(abs(residuals)) + n*d**2) / TSS`, where TSS is the target's total
sum of squares. At `d = 2e-6` seconds the largest bound over the frozen
validation and test groups was `1.722e-5` on the Lusail test subset. Counts,
support decisions, baselines, feature order, split IDs and model selection
use exact comparisons. The loader still verifies the recorded raw-byte
hashes, and `--verify` checks each saved estimator against its own validation
and test predictions with a `1e-10` absolute tolerance.

## Artifacts and scope

The snapshot manifest verifies raw bytes. Git checks out
`modelling/data/academic_history/grid_decisions.json` with LF even when
`core.autocrlf=true`. For a checkout created before that rule, review
`git diff -- modelling/data/academic_history/grid_decisions.json` first. If the
file has no local edits to preserve, restore just its working copy with
`git restore --worktree -- modelling/data/academic_history/grid_decisions.json`.
The academic build writes its JSON and CSV outputs with CRLF on either OS and
hashes the source manifest in the CRLF representation used for the original
release. The input snapshot and artifact loader still verify their file bytes
directly.

Each stage exports `model.joblib`, `metadata.json` and validation/test predictions. RF also exports separate features and labels and a matched rank-only estimator. LR exports the flagged cohort. Metadata includes ordered features, target, split race IDs, coverage, model dependency versions, SHA-256 hashes and evaluation, including per-race RF hits and LR per-circuit and per-compound errors. Only load the local rebuild from this trusted workspace.

Historical availability of finalized publications and observations, archival revision timing, reviewer signoff and v2 approvals remain open. The dashboard offers retrospective academic inference alongside the separately labeled demo and original rank-only replay.

Each stage now also exports a hash-checked `supplemental_evaluation.json`. The lap package adds `joint_support.json`. RF files include actual and predicted driver numbers for each test race, pairwise weekend resampling and ablations with the full model's validation-selected hyperparameters. Original model and CSV hashes and all frozen metrics are preserved. See [supplemental evaluation](../delivery/SUPPLEMENTAL_EVALUATION.json).
