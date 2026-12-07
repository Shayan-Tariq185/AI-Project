# AI2002 F1 Race Prediction and Analytics Dashboard

Final project report · 5 December 2026 · APEX

## Objectives and scope

We built two supervised learning workflows for Formula 1. A Random Forest ranks race entrants for three unordered podium picks after qualifying or after the grid is known. Linear Regression estimates the duration of a clean dry practice flying lap from four predictors. APEX exposes both workflows through Streamlit and retains the earlier synthetic demonstrations and gated production integration.

Formula 1 spectators and student analysts need a clear way to relate pre-race performance to podium outcomes and to explore how circuit, tyre use and track temperature relate to lap duration. Raw timing and weather records are spread across sources and require consistent processing. APEX addresses this problem through an interactive dashboard that presents three unordered podium picks and an estimated clean, dry practice-lap duration, together with measured error and scope limitations.

This project follows Path A: Software-Based AI Application. Its core functions use fitted Random Forest classifiers and a Linear Regression model through a locally running Streamlit interface. The objectives are to construct reproducible historical datasets, evaluate the models on chronologically held-out events, support understandable interactive inference, and preserve pre-race forecasts for later comparison when verified upcoming-event inputs are available. Historical evaluation, synthetic demonstrations and prospective event evidence are presented separately.

## Architecture and model flow

![Figure 1. APEX team architecture diagram based on the code and archived sources [1–2].](architecture.png)

F1Archive [1] supplies qualifying, practice laps and session weather. The Formula 1 official starting-grid archive [2] supplies grid positions and notes. Race classifications contribute the podium label only. The build verifies source integrity, creates stage-specific inputs, partitions entire weekends, fits preprocessing and estimators on 2023, selects using early 2024, and scores late 2024. Hash-checked local packages feed the experimental pages. M1’s synthetic demo functions and the Contract v2 integration bridge are separate paths.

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

Random Forest is appropriate for driver-level tabular classification because podium membership can depend on nonlinear relationships and interactions among pace, qualifying position, weather and starting-grid information. Each decision tree learns feature-based splits from training examples; the forest combines their outputs into a driver score. Selecting the three highest-scoring drivers produces an unordered podium set. The scores are not calibrated probabilities, and the method does not predict exact finishing positions. Matched rank-only models and simple ranking rules test whether the richer features add practical value.

Linear Regression provides an interpretable baseline for a continuous target measured in seconds. It learns coefficients for encoded circuit and compound categories and scaled numerical inputs. A quadratic tyre-age basis permits curvature while the final estimator remains linear in its fitted coefficients. This makes the relationship between inputs and output easier to inspect than a more complex regressor. Its suitability is assessed against training-only circuit and global means; the results show that it does not outperform the circuit-mean baseline on the full repeat-circuit test cohort.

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

Each model selects exactly three drivers. The richer models each match one more driver across the ten test races. Post-qualifying AP and Brier are slightly worse than rank-only, while post-grid is slightly better on both. This is a small retrospective sample with uncalibrated scores and mixed evidence for a general improvement. The paired race bootstrap (10,000 draws, seed 42) gives a descriptive 95% percentile interval of 0.00 to 0.30 hits per race for each richer RF versus its matched RF, with one win, nine ties and a two-sided sign-test p value of 1.0. The interval is unstable with ten races and one non-tie. Neither stage establishes an improvement out of sample.

In São Paulo both richer forests and matched RFs picked Norris, Russell and Tsunoda. Verstappen, Ocon and Gasly actually finished in the top three. In Qatar all four RFs picked Verstappen, Norris and Russell, with only Verstappen matching the actual set of Verstappen, Leclerc and Piastri. The models inherited the matched RF's misses on these events. Pre-race pace and conditions cannot capture in-race incidents, timing or strategy.

| Omitted inputs | Post-qualifying hits/race | Post-grid hits/race |
|---|---|---|
| None | 1.80 | 1.80 |
| Practice gap | 1.80 | 1.80 |
| All session weather | 1.80 | 1.80 |
| Grid slot and pit-lane flag | Not applicable | 1.90 |

Ablations use the same stage roster and split, validation-selected full-model depth and leaf size, and training-only fits. “Practice gap” retains practice weather. “All session weather” removes both qualifying and practice weather. The grid ablation retains the post-grid roster, so it does not represent a post-qualifying workflow. These comparisons are descriptive and do not identify causal feature effects. The supplemental evaluation JSON records matched picks, baseline comparisons and score metrics for all ten races.

## Held-out lap evaluation

All repeat-circuit test laps (983, nine weekends).

| Estimator | MAE (s) | RMSE (s) | R² | Median absolute error (s) | Bias, predicted − actual (s) |
|---|---|---|---|---|---|
| Linear Regression | 2.721 | 3.525 | 0.843 | 2.126 | +2.489 |
| Training circuit mean | 2.438 | 3.031 | 0.884 | 2.142 | +2.283 |
| Training global mean | 7.257 | 8.926 | −0.006 | 7.207 | −0.691 |

Regression improves on the global mean and trails the circuit mean on MAE, RMSE and R². It tends to overpredict durations. Pooled test absolute error at the 90th percentile is 6.60 seconds. This empirical error context is shown in the app. The P90 is descriptive, without individual prediction coverage. Seven of nine within-circuit R² values are negative, indicating poorer squared error than the held-out within-circuit mean reference used by R². That reference differs from the deployable 2023 circuit-mean baseline. Pooled R² also credits between-circuit differences in lap length.

| Evaluation cohort | Accepted / total | LR MAE / RMSE (s) | Circuit mean MAE / RMSE (s) | Global mean MAE / RMSE (s) |
|---|---|---|---|---|
| All repeat-circuit test | 983 / 983 | 2.721 / 3.525 | 2.438 / 3.031 | 7.257 / 8.926 |
| Legacy circuit-wide ranges | 119 / 983 | 2.075 / 2.384 | 2.077 / 2.393 | 7.133 / 8.296 |
| Current UI-supported subset | 36 / 983 | 1.439 / 1.733 | 1.831 / 2.273 | 3.582 / 5.342 |

The current form accepts an observed training circuit, dry compound and integer tyre age combination. Temperature must lie inside the observed training bounds for that exact combination. Interpolation within the interval is allowed, including for sparsely sampled combinations. The policy uses only 2023 training support and performs no refit. It accepts only 3.7% of test laps: Austin 2, Singapore 15 and Yas Marina 19. Legacy limits excluded 864 laps, including 860 temperature violations with overlapping reasons. The joint policy excludes 947 laps. Reports use identical accepted rows for each estimator; the subset cannot characterize results across the entire test set. Validation covers 27/871 repeat-circuit laps with the joint policy and 124/871 under the legacy policy. Unseen-circuit validation has 344 laps and global-mean MAE of 11.542 s; LR abstains.

| Compound | Test laps | MAE (s) | RMSE (s) | Bias (s) |
|---|---|---|---|---|
| HARD | 180 | 3.45 | 4.00 | +3.41 |
| MEDIUM | 391 | 3.19 | 4.15 | +3.00 |
| SOFT | 412 | 1.96 | 2.51 | +1.61 |

| Circuit | Test laps | UI accepted | LR MAE (s) | Train circuit MAE (s) | LR bias (s) |
|---|---|---|---|---|---|
| Austin | 175 | 2 | 2.75 | 2.37 | +2.67 |
| Baku | 29 | 0 | 1.18 | 1.63 | +0.66 |
| Interlagos | 180 | 0 | 1.00 | 1.29 | +0.46 |
| Las Vegas | 46 | 0 | 1.30 | 1.60 | +0.55 |
| Lusail | 175 | 0 | 6.74 | 5.23 | +6.74 |
| Mexico City | 112 | 0 | 2.75 | 1.78 | +2.75 |
| Monza | 101 | 0 | 1.06 | 2.01 | +0.47 |
| Singapore | 79 | 15 | 2.33 | 2.32 | +2.24 |
| Yas Marina Circuit | 86 | 19 | 1.64 | 1.50 | +1.63 |

Lusail dominates the large overprediction tail, with +6.74 s signed LR bias and 6.74 s MAE versus 5.23 s circuit-mean MAE. All 175 laps miss the UI support. Lusail's training temperatures were 38.2–40.7 °C versus 24.5–25.9 °C on test. Baku, Interlagos, Las Vegas, Mexico City and Monza also had disjoint temperature ranges. This supports an observed shift in the captured sessions. It does not identify the cause of the shift. These residuals do not isolate a causal temperature or tyre effect.

## Dashboard and acceptance

![Figure 2. Dutch GP 2024 post-qualifying replay. Source: APEX browser capture from the fitted model.](screenshots/podium.png)

![Figure 3. Dutch GP 2024 post-grid replay. Source: APEX browser capture from the fitted model.](screenshots/podium_grid.png)

Users select a historical weekend and stage, edit pace, weather or eligible grid data and run prediction. Driver identities stay fixed to the historical roster. The actual podium is disclosed after inference. Artifact failures surface in the page without substituted predictions.

![Figure 4. Austin dry practice inference. Source: APEX browser capture from the fitted model.](screenshots/lap.png)

Users select a supported circuit/compound and provide tyre age and temperature within the observed joint training support. Results display in seconds and mm:ss.sss. Qualifying and race laps, wet conditions and unseen circuit layouts are outside this model’s evaluated scope.

The primary Podium forecast offers source-backed upcoming packet entry and a separate user-entered RF scenario, alongside the preserved synthetic demo. The packet requires a full stage roster, qualifying pace gap and rank and qualifying-session weather. Post-grid also requires a published final grid and pit-lane disposition. Practice is optional with provenance for any supplied values. Operator-provided observation and publication times must be at or before the cutoff, and inference and saving must precede race start. An independent operator-supplied FIA or Formula 1 result packet can be compared later without editing the original snapshot. A separate provider mode performs retrieval and cross-checking. A genuine prospective race demonstration and independent release approval remain open. Scenarios and retrospective replays cannot be archived as upcoming forecasts.

Windows verification on the numerical-reproducibility revision completed with 268 tests passed, 22 subtests passed, one test skipped, and no failures or errors. The skipped test requires the separately rebuilt legacy rank-only Random Forest artifact; it does not cover the two richer podium models or the practice-lap model. The model rebuild and saved validation/test prediction-parity checks passed for all three academic models. After the subsequent presentation-only UI changes, seven Streamlit app-flow tests passed; the complete suite was not rerun after that UI revision.

Manual checks confirmed post-qualifying and post-grid inference for the held-out 2024 Dutch Grand Prix. Both selected Norris, Verstappen and Piastri and matched two of the three archived podium finishers; the stages produced different scores. The practice-lap form returned 99.189 seconds for Austin, HARD tyres, age one lap and 37.90 degrees Celsius, then 99.332 seconds for age two laps and 38.15 degrees Celsius. The fictional archive displayed its timestamps and a two-of-three comparison. These checks demonstrate local interaction and historical inference, not a genuine forecast captured before a live race.

## Public ingestion and evidence reconciliation

The public event panel checks official Formula 1 UTC schedules against OpenF1 meeting/session identifiers and Jolpica season, round and circuit. The timestamped FIA entry list verifies the race roster separately from FP-only entrants. FIA publications are dated using their explicitly published timezone. A source response keeps its original bytes and SHA-256, capture UTC, separately observed UTC when provided, and an explicit publication UTC only where documented. A pre-cutoff capture proves present access when publication time is unknown. Official qualifying, grid and result rows are cross-checked; ambiguous revisions, absent weather or inconsistent rosters stop the affected stage. Optional practice values are retained only when supported by the evidence and otherwise use the frozen pipeline's missing-data treatment.

![Figure 5. APEX capture of the Qatar readiness check before normal qualifying. The display records provider access and schedule evidence without generating a forecast.](screenshots/public_event.png)

Qatar's normal qualifying was confirmed for 28 November 2026, 18:00–19:00 UTC, with race start 29 November at 16:00 UTC. Abu Dhabi qualifying was confirmed for 5 December, 14:00–15:00 UTC, with race start 6 December at 13:00 UTC [4–7]. At the 28 November pre-qualifying check, no eligible forecast or final result was available. Formula 1 and Jolpica schedule reads succeeded. OpenF1 session discovery succeeded initially, while session-specific sources and later refreshes returned 401. The FIA Qatar index and entry list loaded. The list confirms 22 race entrants. A practice timing PDF and requests to the Abu Dhabi index remained unavailable. The separate Qatar 2024 example uses frozen held-out predictions and was explicitly saved as retrospective.

The shared academic adapter scores a validated packet with the saved RF only within the actual pre-race window. For a successful provider run, local evidence retains the packet, model and source hashes, timestamps, raw scores and picks. A later FIA final classification and matching official results table append a versioned result edition. The archive compares the first eligible prediction per event/stage with the latest verified edition. DNS, DNF, disqualification and nonclassification remain explicit. Ambiguous driver IDs or omitted rows require review. Academic performance is separate from all simulated scenarios and frozen historical tests.

The machine-readable release gate report verifies source and artifact hashes, academic feature order, and objective evidence timing and roster rules for supplied packets. It exposes the original v2 package checks independently. V2 production remains UNAPPROVED pending an authorized independent review, reviewed handoff and compatible approved artifacts.

## Limitations and submission

The new cache contains 2023–2024 data from public historical endpoints. It represents a fixed snapshot with observed times and digest-verified retrieval, plus official archived grid tables. Contract v2 requires reviewed source publication times, roster and identity anchors and approvals. These conditions remain outstanding. Drivers, circuit surfaces, car development and weather can change across seasons. The lap results are conditional on a clean, fast and dry completed lap. Fuel load, driver effects and track evolution are unmodelled.

The project is demonstrated through a locally running Streamlit application, consistent with the instructor's clarification that Streamlit Community Cloud hosting is not required. The final group submission consists of one ZIP uploaded to Google Classroom containing runnable source code, this report, presentation slides, evaluation evidence and setup instructions. The source snapshot and documented commands support rebuilding the academic models after dependency installation. Generated model binaries, raw new provider captures, virtual environments, secrets and unrelated working folders are excluded from the source-only package.

## Conclusion

APEX runs two saved Random Forest podium models in Streamlit, one after qualifying and one after the starting grid is available. Each averaged 1.80 correct picks out of three per held-out race, compared with 1.70 for its matched qualifying-rank baseline. The saved Linear Regression estimates the duration of a clean, dry practice lap. Across the 983 repeat-circuit test laps, its mean absolute error was 2.721 seconds versus 2.438 seconds for the circuit-mean baseline. On the 36 laps accepted by the app's stricter input checks, the errors were 1.439 and 1.831 seconds, respectively. The small accepted subset limits how broadly that comparison applies.

The local Streamlit app makes both prediction workflows reproducible from the packaged sources. The results describe a fixed 2023–2024 retrospective evaluation, with limited lap coverage and unresolved qualifying-weather evidence for the Qatar 2026 scenario. Overall, APEX demonstrates a complete machine learning workflow, from data preprocessing and model training to evaluation and interactive inference.

## Source references

- [1] F1Archive public API, session timing, weather, qualifying, and classification records. [API reference](https://f1archive.org/api/docs)
- [2] Formula 1 official historical starting grids, linked from the results index. [2023 index](https://www.formula1.com/en/results/2023/races) · [2024 index](https://www.formula1.com/en/results/2024/races)
- [3] OpenF1 data definitions used by the original M2 handoff. [OpenF1 documentation](https://openf1.org/docs/)
- [4] Formula 1 2026 official schedules [Qatar](https://www.formula1.com/en/racing/2026/qatar) and [Abu Dhabi](https://www.formula1.com/en/racing/2026/united-arab-emirates).
- [5] FIA [decision document directory](https://www.fia.com/documents/championships/fia-formula-one-world-championship-14/).
- [6] Jolpica [2026 calendar endpoint](https://api.jolpi.ca/ergast/f1/2026/) and [API rate limits](https://github.com/jolpica/jolpica-f1/blob/main/docs/rate_limits.md).
- [7] OpenF1 [public and live access documentation](https://openf1.org/docs/).
