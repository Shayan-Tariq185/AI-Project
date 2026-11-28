# AI2002 F1 Race Prediction and Analytics Dashboard

Final project report · 28 November 2026 · APEX

## Objectives and scope

We built two supervised learning workflows for Formula 1. A Random Forest ranks race entrants for three unordered podium picks after qualifying or after the grid is known. Linear Regression estimates the duration of a clean dry practice flying lap from four predictors. APEX exposes both workflows through Streamlit and retains the earlier synthetic demonstrations and gated production integration.

We found no official course brief or rubric in the checkout. The evaluation follows the project requirements and modelling contracts in the repository. The intended production release remains a separate approval process.

## Architecture and model flow

![Architecture diagram](architecture.png)

Public archives supply qualifying, practice laps and session weather. The Formula 1 official starting-grid archive supplies grid positions and notes. Race classifications contribute the podium label only. The build verifies source integrity, creates stage-specific inputs, partitions entire weekends, fits preprocessing and estimators on 2023, selects using early 2024, and scores late 2024. Hash-checked local packages feed the experimental pages. M1’s synthetic demo functions and the Contract v2 integration bridge are separate paths.

## Data, schema and preprocessing

| Workflow | IDs and timing | Inputs | Target and rows |
|---|---|---|---|
| Post-qualifying | Weekend and qualifying entrant, after normal qualifying | Qualifying rank and gap, preceding normal practice pace gap, practice and qualifying air temperature, track temperature and rainfall | Top-three race classification; 919 entrant rows, 46 weekends |
| Post-grid | Same weekend and official start roster | Post-qualifying inputs plus numeric slot and explicit pit-lane flag | Top-three race classification; 918 entrant rows, 46 weekends |
| Practice-lap regression | Weekend, session, driver and lap key | Circuit, dry compound, tyre age at lap start and observed track temperature | Lap duration in seconds; 4,126 fast eligible practice laps, 40 weekends |

The post-qualifying model uses the final normal practice ending before qualifying, plus qualifying classification and weather bounded to the qualifying session. Practice data alone would be available earlier, so the persisted post-qualifying schema does not support a pre-qualifying forecast. The post-grid model uses the standalone official grid table and named pit-lane notes. Thirty-four pit starters have a null slot and a binary indicator. Archived sources capture event observations but do not attest historical publication times or all revisions.

There are 12 missing qualifying positions and gaps and 43 missing practice gaps at each podium stage. The RF pipeline learns median values and adds missingness indicators from training. It processes pit-lane entrants explicitly. Identities and target fields are excluded from the estimator input columns. Race labels remain in separate tables.

The original M2 lap handoff logged 2,116 candidates and 216 boundary exceptions, yielding 1,900 retained candidates under a production quarantine. The academic cohort uses a separate public timing snapshot with archived pit-in, pit-out, deletion, accuracy and track-status observations. We require unique timed laps with three positive sectors, valid boundaries, clear track status, no pit markers, no recorded deletion and a consistent adjacent-lap tyre history. The selected age preserves prior use of the tyre set. Dry weather is selected at or before lap start, from the same session and within 300 seconds. A 107% session pace cutoff flags 2,927 of 7,053 eligible rows for review and leaves 4,126 for modelling. It defines the retrospective target cohort. The cutoff never enters inference or the held-out circuit baselines.

The academic LR uses four supportable input concepts in place of the full thirteen-feature Contract v2 path. Driver, rolling pace and other context would require stronger historical guarantees and join coverage. The academic contract documents precise fields and joins. [Academic feature contracts](../modelling/HISTORICAL_EXPERIMENTS.md)

## Algorithms and split

| Workflow | Train (2023) | Validation (early 2024) | Test (late 2024) |
|---|---|---|---|
| Each Random Forest | 22 weekends | 14 weekends | 10 weekends |
| Linear Regression | 19 weekends / 1,928 laps | 12 weekends / 1,215 laps | 9 weekends / 983 laps |

Each classifier uses 300 decision trees, a fixed seed and a single worker. Validation selects depth and minimum leaf size by top-three set overlap, average precision and Brier score. On the same stage rosters and split we train rank-only comparators and score qualifying and grid top-three rules. The preserved original 12-race rank-only replay follows its independent seven/two/three protocol and averaged 1.667/3 on its own test.

The lap pipeline one-hot encodes circuit and compound and scales numeric inputs on training. Ordinary least squares fits the coefficients. Validation on known circuits selects a quadratic age basis over a linear age basis. Montreal, Shanghai and Imola contribute 344 unseen-circuit validation laps. The circuit model abstains on those; the training-global-mean comparator is scored separately. All test laps are from nine repeated circuits. The held-out circuit baseline uses only 2023 lap durations.

## Held-out podium evaluation

| Stage or comparator | Hits / race | Exact three | AP | Brier | Precision / recall / F1 at 3 |
|---|---|---|---|---|---|
| Post-qualifying RF | 1.80 | 10% | 0.5955 | 0.08219 | 0.600 / 0.600 / 0.600 |
| Matched qualifying-rank RF, post-qualifying | 1.70 | 0% | 0.5977 | 0.08151 | 0.567 / 0.567 / 0.567 |
| Post-grid RF | 1.80 | 10% | 0.6184 | 0.08041 | 0.600 / 0.600 / 0.600 |
| Matched qualifying-rank RF, post-grid | 1.70 | 0% | 0.5977 | 0.08144 | 0.567 / 0.567 / 0.567 |
| Qualifying and grid rules, where applicable | 1.70 | 0% | — | — | 0.567 / 0.567 / 0.567 |

Each model selects exactly three drivers. The richer models each match one more driver across the ten test races. Post-qualifying AP and Brier are slightly worse than rank-only, while post-grid is slightly better on both. This is a small retrospective sample with uncalibrated scores and mixed evidence for a general improvement. Per-race results and predictions are exported alongside each artifact.

## Held-out lap evaluation

| Estimator | MAE (s) | RMSE (s) | R² | Median absolute error (s) | Bias, predicted − actual (s) |
|---|---|---|---|---|---|
| Linear Regression | 2.721 | 3.525 | 0.843 | 2.126 | +2.489 |
| Training circuit mean | 2.438 | 3.031 | 0.884 | 2.142 | +2.283 |
| Training global mean | 7.257 | 8.926 | −0.006 | 7.207 | −0.691 |

Regression improves on the global mean and trails the circuit mean on MAE, RMSE and R². It tends to overpredict durations. Pooled test absolute error at the 90th percentile is 6.60 seconds. This empirical error context is shown in the app. It does not establish an individual prediction interval.

| Compound | Test laps | MAE (s) | RMSE (s) | Bias (s) |
|---|---|---|---|---|
| HARD | 180 | 3.45 | 4.00 | +3.41 |
| MEDIUM | 391 | 3.19 | 4.15 | +3.00 |
| SOFT | 412 | 1.96 | 2.51 | +1.61 |

| Circuit | Laps | MAE (s) |
|---|---|---|
| Austin | 175 | 2.75 |
| Baku | 29 | 1.18 |
| Interlagos | 180 | 1.00 |
| Las Vegas | 46 | 1.30 |
| Lusail | 175 | 6.74 |
| Mexico City | 112 | 2.75 |
| Monza | 101 | 1.06 |
| Singapore | 79 | 2.33 |
| Yas Marina Circuit | 86 | 1.64 |

## Dashboard and acceptance

![Random Forest podium replay in APEX](screenshots/podium.png)

Users select a historical weekend and stage, edit pace, weather or eligible grid data and run prediction. Driver identities stay fixed to the historical roster. The actual podium is disclosed after inference. Artifact failures surface in the page without substituted predictions.

![Practice-lap inference in APEX](screenshots/lap.png)

Users select a supported circuit/compound and provide tyre age and temperature within observed marginal bounds. Results display in seconds and mm:ss.sss. Qualifying and race laps, wet conditions and unseen circuit layouts are outside this model’s evaluated scope.

Acceptance covered the original dashboard and gates, actual model inference in Streamlit AppTest, hash tamper rejection, whole-weekend chronology, the M2 validator and M3 adapter/model tests. The acceptance record lists exact runs and clean-build evidence. [Final two-model acceptance](FINAL_TWO_MODEL_ACCEPTANCE.md)

## Limitations and submission

The new cache contains 2023–2024 data from public historical endpoints. It represents a fixed snapshot with observed times and digest-verified retrieval, plus official archived grid tables. Contract v2 requires reviewed source publication times, roster and identity anchors and approvals. These conditions remain outstanding. Drivers, circuit surfaces, car development and weather can change across seasons. The lap results are conditional on a clean, fast and dry completed lap. Fuel load, driver effects and track evolution are unmodelled.

The source snapshot, code, saved model paths, recorded test predictions and build commands support offline inference after dependency installation. The submission includes an editable report, slides and a five-minute demo script. Confirm the required upload format with the course team.

## Source references

- F1Archive public API, session timing, weather, qualifying, and classification records. [API reference](https://f1archive.org/api/docs)
- Formula 1 official historical starting grids, linked from the results index. [2023 index](https://www.formula1.com/en/results/2023/races) · [2024 index](https://www.formula1.com/en/results/2024/races)
- OpenF1 data definitions used by the original M2 handoff. [OpenF1 documentation](https://openf1.org/docs/)
