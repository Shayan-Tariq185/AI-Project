# APEX: shared demo and viva handoff

Prepared for Shayan, Mahrukh and Ahmad. This guide follows the current four-menu application and the saved academic models. It is a study guide, not a claim about which individual authored every file. The responsibilities below follow the agreed team division; describe shared implementation and integration honestly.

## 1. The explanation everyone should know

APEX is a local Streamlit application for two supervised machine-learning tasks in Formula 1. Random Forest classifiers estimate podium membership using qualifying performance, available practice pace, session weather and, in a later stage, starting-grid information. A separate Linear Regression estimates the duration of a clean, dry practice lap from circuit, tyre compound, tyre age and track temperature. We train on earlier historical data, select settings using validation data, and evaluate on held-out later events. Users enter or edit inputs, run saved models, inspect outputs and see evaluation context.

Short introduction to say aloud:

> Our project is APEX, an F1 prediction and analytics dashboard. We built two ML tasks: selecting three unordered podium contenders with Random Forest, and estimating clean, dry practice-lap duration with Linear Regression. Streamlit connects the inputs, trained models, predictions and evaluation results in one interface.

Registered scope: the Google Sheet names Random Forest Classification, Linear Regression, podium prediction from qualifying/practice/weather/grid information, and lap prediction from tyre compound/age/track temperature. It does not explicitly require a live 2026 forecast. The instructor accepted local Streamlit instead of cloud hosting. Do not claim historical replay is a genuine forecast saved before the historical race.

## 2. What is ML about this project?

We supply examples with input features X and known target values y. Calling `.fit(X, y)` learns model parameters from training examples. At demonstration time, the app loads the fitted pipeline and calls `.predict_proba(X)` or `.predict(X)` on user-selected inputs. It does not retrain when the prediction button is clicked.

The earlier hand-written demo formulas are not the final main prediction workflows. They remain in supporting modules for compatibility, but the main four-menu app runs the saved academic models.

We use scikit-learn implementations. We implemented the project-specific data collection, preprocessing, feature/target construction, time-based evaluation, model selection, persistence, validation, integration and UI. Do not say we wrote the Random Forest algorithm itself from scratch.

## 3. System map

```text
Historical API responses + official grid tables
    -> archived snapshot, source URLs, timestamps and SHA-256 digests
    -> historical_data.build_tables()
    -> driver-level podium rows / lap-level regression rows
    -> whole-weekend chronological train / validation / test split
    -> preprocessing fitted on training only
    -> train candidates and select using validation
    -> evaluate frozen models on test
    -> model.joblib + metadata + prediction CSVs + evaluation JSON
    -> Streamlit loads and checks the saved model
    -> user inputs -> validation -> inference -> readable output
```

Separate optional event flow:

```text
Reviewed event packet or provider captures
    -> source/time/roster validation
    -> existing saved RF, no retraining
    -> save immutable forecast before race start
    -> later independent official result
    -> match comparison without replacing the forecast
```

## 4. What each person is responsible for explaining

### Shayan: interface and integration

- The four sidebar pages, widgets, forms and output presentation.
- How the prediction button reaches the actual model.
- Why separate models serve podium and lap tasks.
- Model-loading errors and invalid inputs must produce clear errors, not silent synthetic outputs.
- Saved forecasts, timestamps, JSON export and local persistence.
- The racing theme, responsive layout, bundled fonts and team credits.
- Environment setup, local launch, tests and the live demonstration.

First files to open: `app.py`, `f1_dashboard/historical_page.py`, `f1_dashboard/academic_inputs.py`, `f1_dashboard/ui.py`, `assets/theme.css`, `f1_dashboard/archive.py`, `tests/test_app.py`.

### Mahrukh: data and race inputs

- Data sources and the distinction between the original OpenF1/Jolpica/FIA handoff and the final academic historical snapshot.
- What one driver row and one lap row represent.
- Pace gaps, qualifying rank, grid slots, weather windows and pit-lane flags.
- Cleaning criteria, missing data, time joins, excluded laps and source provenance.
- Why outcome labels are separate from inference inputs.
- Historical publication-time limitations and why digest verification is not source approval.

First files to open: `modelling/collect_m2_history.py`, `modelling/build_training_table.py`, `modelling/build_lap_table.py`, `modelling/collect_historical_experiments.py`, `modelling/historical_data.py`, `modelling/data/academic_history/manifest.json`.

### Ahmad: training and evaluation

- Binary podium classification versus continuous lap regression.
- How Random Forest and Linear Regression work.
- The scikit-learn preprocessing pipelines.
- Chronological splits, validation-selected settings and untouched test data.
- All reported metrics, matched baselines and limitations.
- Model serialization, metadata, feature order, version checks and numerical reproducibility.

First files to open: `modelling/historical_experiments.py`, `modelling/supplemental_evaluation.py`, `modelling/lap_support.py`, the `academic_v1` artifact metadata, and `tests/test_historical_experiments.py`.

Every member must also explain the other two members' pipeline at a high level. Ownership is a division of responsibility, not a reason to be unable to answer.

## 5. Data sources: say this accurately

The final 46-weekend academic experiment uses a cached F1Archive historical snapshot for qualifying, practice timing, session weather and race classifications, plus official Formula 1 starting-grid tables and explicit reconciliation notes.

The original M2 work and optional event paths also use OpenF1, Jolpica and FIA documents. Do not describe every final model feature as coming directly from OpenF1; that would not match the final academic collection code.

`collect_historical_experiments.py` records response bodies, source URLs, retrieval times and hashes. The checked-in snapshot is reproducible without downloading the original sources again. A hash establishes that bytes match the recorded snapshot; it does not prove a provider was correct or a document was published before a historical forecast cutoff.

## 6. Podium task: inputs, target and prediction

One row represents one driver in one race weekend. The target is binary:

- `podium = 1`: the driver finished in the top three of the archived race classification.
- `podium = 0`: the driver did not.

Post-qualifying has nine raw features:

| Feature | Meaning |
| --- | --- |
| qualifying_position | Archived qualifying rank; missing for unclassified/disqualified cases |
| qualifying_gap_seconds | Driver's best valid Q1/Q2/Q3 time minus the fastest such session time, in seconds |
| practice_gap_seconds | Best eligible lap in the selected final preceding normal practice, minus the session reference |
| qualifying_air_temp_c | Median air temperature within the qualifying window |
| qualifying_track_temp_c | Median track temperature within that window |
| qualifying_rainfall | Whether rain was observed in the qualifying window, encoded 0/1 |
| practice_air_temp_c | Median air temperature within the practice window |
| practice_track_temp_c | Median track temperature within that window |
| practice_rainfall | Whether rain was observed in that practice window, encoded 0/1 |

Post-grid has those nine plus `grid_position` and `pit_lane`: 11 raw features. Feature count before preprocessing is not necessarily the transformed count because the RF imputer can add missingness indicators.

A grid slot is the starting position, not necessarily the qualifying result: penalties and pit-lane starts can change it. A pit-lane starter has `pit_lane = 1` and a missing numeric grid slot, not an invented grid rank. Withdrawals can change the stage roster. There are 919 post-qualifying rows and 918 post-grid rows across 46 weekends.

The model receives only the declared feature columns. Driver names/numbers identify and display rows; they are not model input features. Race results supply the target, not an inference feature.

The RF produces a score for podium membership for every driver. The app sorts scores descending, uses driver number to break ties deterministically, and selects the first three. This is classification followed by a within-race top-three selection. We do not train a full finishing-order model.

The display is an unordered set. Driver card order is a presentation choice, not predicted P1/P2/P3. The three scores do not need to sum to one. Do not call the scores calibrated probabilities.

## 7. How the Random Forest works

A decision tree repeatedly splits examples using feature conditions. Classification splits seek purer child groups; scikit-learn's default criterion here is Gini impurity. A forest combines many trees, reducing sensitivity to any one tree. Bootstrapped training samples and feature subsampling create diversity. `predict_proba` averages class probability estimates from trees; it is not simply a ranking by qualifying position.

Our implementation uses 300 trees, `random_state=42`, and `n_jobs=1`. Validation considers `(max_depth, min_samples_leaf)` candidates `(3,3)`, `(5,3)`, `(None,3)` and `(5,8)` for both rich and matched rank-only models. Selection first maximizes mean correct picks/race, then average precision, then minimizes Brier score.

Selected rich-model settings:

- Post-qualifying: maximum depth 3, minimum samples per leaf 3.
- Post-grid: maximum depth 5, minimum samples per leaf 8.
- The matched rank-only comparator for each stage selected depth 3, leaf size 3.

Why RF: nonlinear tabular relationships, interactions between pre-race features, and a reasonable baseline for small structured datasets. Limitations: small number of independent weekends, correlated driver rows, uncalibrated scores, and incidents/strategy/future changes not represented by the inputs.

Why not an LLM or neural network: this is structured supervised data; RF/LR are interpretable, computationally modest and match the registered algorithms. A larger model is not automatically better with this dataset.

## 8. Lap task and cleaning

One row represents an eligible historical practice lap. Inputs are `circuit`, `compound`, `tyre_age_laps`, and `track_temperature_c`. The target is `duration_s`, a continuous time in seconds.

This is not a prediction of a race finish, a qualifying lap, a wet lap, or an arbitrary fastest possible lap. Say "clean, dry practice-lap estimate within supported inputs."

The builder checks positive lap/sector timing, accuracy, no pit entry/exit, clear track status, no deletion, unique keys and boundaries inside the practice session. The opening lap is excluded. Tyre age is corroborated using the previous timed lap's compound and age. A same-compound previous observation supports consistency; no tyre-set serial is available, so do not claim complete physical-set identification.

Weather joins use the most recent distinct sample at or before lap start, with maximum age 300 seconds; dry weather and available track temperature are required. This is a backward time join, not a join to future observations.

The historical builder yields 7,053 eligible timing/input records across 40 weekends before the pace filter. A 107% session reference flags 2,927 slow records and leaves 4,126 modelling laps. The reference defines the retrospective pace cohort; it is not a predictor or a baseline. Fuel load, traffic, driver effects and track evolution are not explicitly modelled. Do not claim that all remaining laps are physically comparable in every respect.

## 9. How the regression works

Conceptually:

```text
estimated seconds = intercept
  + circuit-category effects
  + compound-category effects
  + coefficient * scaled tyre age
  + coefficient * scaled age squared
  + coefficient * scaled track temperature
```

The exact fitted coefficients are learned; do not invent them. One-hot encoding converts categorical inputs into indicator columns, dropping one reference category. StandardScaler learns means and standard deviations from training numeric inputs. PolynomialFeatures provides age and age squared for the quadratic candidate. The estimator is still linear in its coefficients, so this remains Linear Regression with engineered features.

The estimator fits least squares (minimizing squared residuals). Validation compares a linear-age and quadratic-age candidate using MAE and selected the quadratic-age version. MAE is a selection/evaluation metric; it is not the estimator's training loss.

Circuit/compound encoding, scaling and regression are saved together as a Pipeline. Inference uses the fitted transformers, not freshly fitted ones.

### Why does the form restrict input choices?

The final UI requires a circuit seen in training, a supported dry compound and an observed circuit/compound/integer-age combination. Temperature must lie between the minimum and maximum training temperatures for that exact combination. Interpolation inside that range is allowed, even if data are sparse.

This avoids displaying arbitrary extrapolation as supported ML. It does not guarantee accuracy. Only 36 of 983 test laps meet the current strict joint policy, across three circuits. That is a coverage limitation, not 36 total training rows and not proof the model only has 36 examples.

## 10. Train, validation, test and leakage

| Task | Train | Validation | Test |
| --- | --- | --- | --- |
| Each podium stage | 22 weekends, 2023 | 14 weekends, early 2024 | 10 weekends, late 2024 |
| Lap model | 19 weekends, 1,928 laps | 12 weekends, 1,215 laps | 9 weekends, 983 laps |

Within validation, 344 laps are from unseen circuits; the LR abstains on those and their global-mean baseline is reported separately. Known-circuit validation contains 871 laps.

Splits group whole weekends and follow time. A random driver-row/lap-row split could place closely related rows from one event on both sides and give optimistic scores. We fit imputers, encoders, scalers, model parameters and support bounds using training data only. We select hyperparameters using validation. The selected model is not refitted on combined train+validation in this academic pipeline. Test evaluates the frozen choice.

The UI offers train, validation and test races, and labels the split. Use a test race to demonstrate generalization. If you show a training race, do not present that result as held-out performance.

Archived actual podium labels are read after predictions for comparison, but the stronger leakage protection is that labels/IDs are excluded from model features. Merely hiding an actual result on screen would not by itself prevent leakage.

Historical source-publication timings are not fully attested, so claim retrospective time-aware evaluation, not independently proven historical live availability.

## 11. Results to memorize

### Podium

- Each rich RF: mean 1.80 correct picks out of 3 per test race.
- Matched rank-only RF / applicable simple qualifying or grid rule: 1.70 / 3.
- Ten test races: rich RFs got 18 correct selections across 30 picks; matched baseline got 17.
- Exact-three rate: 10%, one of ten races. This is different from mean overlap.
- Precision@3, recall@3 and F1@3 are 0.60 here because exactly three are selected and there are three actual positives per race.
- Post-qualifying AP about 0.5955, Brier about 0.08219.
- Post-grid AP about 0.6184, Brier about 0.08041.
- The richer post-qualifying model was slightly worse than its matched rank-only RF on AP/Brier; post-grid was slightly better. Do not claim universal improvement.
- The gain in overlap is only one extra correct pick across ten races. Ablations and limited paired evidence do not establish strong general superiority.

Example outcomes for both rich stages:

| Test race | Correct picks |
| --- | --- |
| Dutch 2024 | 2 / 3 |
| Singapore 2024 | 3 / 3 |
| Qatar 2024 | 1 / 3 |
| Sao Paulo 2024 | 0 / 3 |

You may use Singapore as an additional demonstration, but do not choose only the best example and imply every race performs that way.

### Lap

| Same-row comparison | Linear Regression | Training circuit mean |
| --- | --- | --- |
| All 983 repeat-circuit test laps: MAE | 2.721 s | 2.438 s |
| All 983: RMSE | 3.525 s | 3.031 s |
| All 983: pooled R-squared | 0.843 | 0.884 |
| Strict UI-supported 36 laps: MAE | 1.439 s | 1.831 s |

Overall the LR beats the global-mean MAE (7.257 s), but loses to the circuit mean. It overpredicts on average, bias about +2.489 s. The subset contains only 36 laps from three circuits; never advertise its 1.44-second error as universal accuracy.

MAE 2.72 s means average absolute error on that test cohort, not every prediction is within 2.72 s. P90 absolute error is about 6.60 s, a descriptive test statistic, not a guaranteed per-input interval. R-squared 0.843 does not mean "84.3% accuracy."

## 12. Vocabulary everyone should understand

| Term | Plain explanation / project example |
| --- | --- |
| AI | Broad field of systems performing tasks associated with intelligence |
| Machine learning | Learning relationships from examples rather than specifying every prediction rule |
| Supervised learning | Training with known targets: podium labels or measured lap durations |
| Classification | Predict a class; driver podium membership is binary |
| Regression | Predict a number; lap time is continuous seconds |
| Feature / X | Input such as qualifying gap, compound or temperature |
| Target / label / y | Known outcome used for training/evaluation |
| Sample / row | One driver-event or one lap, depending on the task |
| Training / fit | Learn parameters from the training partition |
| Inference / predict | Apply a saved fitted model to inputs |
| Parameter | Learned tree splits or regression coefficients |
| Hyperparameter | Setting chosen before fitting, such as tree depth |
| Validation | Separate data used to choose hyperparameters/model design |
| Test / held-out | Later data reserved for final evaluation |
| Generalization | Performance on examples outside training |
| Overfitting | Fitting training details that do not generalize |
| Underfitting | Model is too simple to capture useful structure |
| Leakage | Supplying outcome/future/test information to training or predictors |
| Imputation | Fill missing values using a rule learned on training, here medians |
| Missingness indicator | Extra feature noting whether an original value was absent |
| One-hot encoding | Encode categories as separate binary indicators |
| Scaling | Transform numerics using training means/standard deviations |
| Pipeline | Saved sequence of preprocessing and estimator |
| Ensemble | Several models combined; RF combines trees |
| Bagging/bootstrap | Train trees on resampled examples to create diversity |
| Gini impurity | Measure of mixed classes used to choose tree splits |
| Max depth | Limit to tree complexity |
| Minimum leaf samples | Minimum training examples in a terminal leaf |
| Random seed | Fixed pseudo-random starting state to help repeatability |
| Calibration | Whether a stated probability agrees with empirical event frequency |
| Baseline | Simple comparison such as top qualifying ranks or circuit mean |
| Ablation | Remove an input group and re-evaluate to examine contribution |
| MAE | Mean absolute difference between predicted and actual seconds |
| RMSE | Square root of mean squared error; emphasizes large misses |
| Residual | Observed-minus-predicted by common convention; check code for sign |
| Bias in our tables | Mean predicted-minus-actual; positive means slower predicted times |
| R-squared | Squared-error performance relative to predicting the evaluated cohort mean |
| Precision@3 | Correctly selected podium drivers divided by three selections |
| Recall@3 | Actual podium drivers recovered divided by three true podium drivers |
| F1@3 | Harmonic mean of precision and recall |
| Average precision | Summary of positive-class ranking across thresholds; higher is better |
| Brier score | Mean squared error between class score and binary outcome; lower is better |
| Class imbalance | About three podium drivers versus many non-podium drivers per race |
| Cutoff | Latest allowable time for inputs to a particular forecast |
| UTC | Shared time standard used for cutoff/start comparisons |
| SHA-256 | Content digest used to detect changed bytes |
| Artifact | Saved model and related metadata/data files |
| Serialization / joblib | Save and reload a fitted Python model |
| Metadata | Feature order, versions, source/model hashes, splits and metrics |
| Schema / contract | Expected field names, types and meaning |
| Cache / snapshot | Retained source response so it can be checked and reused |
| Provenance | Where data came from and its retrieval/publication details |
| API | Programmatic source of structured data |
| JSON / CSV | Structured object format / row-and-column text format |
| Streamlit form | Collect edits and submit them together |
| Session state | Values kept across reruns for one browser session, not permanent disk storage |
| Persistence | Disk-saved forecast records survive app restarts |
| Idempotence | Repeating the same operation does not create a different duplicate result |
| Counterfactual scenario | Edited historical inputs compared with the unchanged original outcome |
| Distribution shift | New conditions differ from training, for example test track temperatures |
| Extrapolation | Predict beyond observed support; the lap UI restricts this |

## 13. Code map and what to point to

Line numbers refer to the reviewed local files; search for function names if later edits shift lines.

| Question | File and location |
| --- | --- |
| Four menus / app routing | `app.py:9` (`PAGES`); page routing below `render_about` |
| Archive page and opt-in fictional example | `app.py:24`, `render_archive` |
| Model explanation page | `app.py:71`, `render_about` |
| Theme and team names | `f1_dashboard/ui.py:25`, `apply_theme`; `sidebar_note` at line 35; `assets/theme.css` |
| Driver cards, deliberately unordered | `f1_dashboard/ui.py:75`, `picks_cards` |
| Race selection and RF inference button | `f1_dashboard/historical_page.py:18`, `_render_podium` |
| Actual RF inference / top three | Same function: `predict_proba`, sort by score and driver number, `.head(3)` |
| Actual archived comparison | Same function: load `labels.csv`, set intersection |
| Lap support validation | `f1_dashboard/historical_page.py:56`, `lap_input`; `modelling/lap_support.py:6` |
| Lap form, predict and seconds formatting | `f1_dashboard/historical_page.py:63`, `_render_lap` |
| Missing/tampered model error | `f1_dashboard/historical_page.py:108`, `render` exception handler |
| Complete driver field and numeric checks | `f1_dashboard/academic_inputs.py:9`, `podium_inputs` |
| Historical collection | `modelling/collect_historical_experiments.py:55`, `collect_event` |
| Exact features | `modelling/historical_data.py:17` through `LAP_FEATURES` |
| Session boundaries | `modelling/historical_data.py:45`, `session_window` |
| Weather aggregation | `modelling/historical_data.py:64`, `weather_features` |
| Clean-lap rules and backward weather join | `modelling/historical_data.py:75` and `practice_rows` at line 85 |
| Official grid parsing | `modelling/historical_data.py:137`, `parse_grid` |
| Binary podium labels | `modelling/historical_data.py:168`, `podium_rows` |
| Source integrity / create tables | `modelling/historical_data.py:193`, `build_tables` |
| Chronological split | `modelling/historical_experiments.py:44`, `split_races` |
| RF preprocessing and constructor | `modelling/historical_experiments.py:60`, `forest` |
| Top-three selection for evaluation | `modelling/historical_experiments.py:68`, `top_flags` |
| Podium metrics | `modelling/historical_experiments.py:73`, `rf_metrics` |
| Train RF candidates / validation selection | `modelling/historical_experiments.py:86`, `train_rf` |
| Regression preprocessing and estimator | `modelling/historical_experiments.py:150`, `regression` |
| Lap metrics | `modelling/historical_experiments.py:162`, `lr_metrics` |
| Train LR, support bounds and baselines | `modelling/historical_experiments.py:169`, `train_lr` |
| Version/hash checks and load | `modelling/historical_experiments.py:222`, `load_artifact` |
| Save model and metadata | `modelling/historical_experiments.py:244`, `train` |
| Reload prediction parity | `modelling/historical_experiments.py:269`, `verify` |
| Joint support / ablations / paired evidence | `modelling/supplemental_evaluation.py` |
| Manual event packet fields/timing | `f1_dashboard/academic_forecast.py:89`, `validate_packet` |
| Event inference snapshot | `f1_dashboard/academic_forecast.py:140`, `predict_event` |
| Official result matching | `f1_dashboard/academic_forecast.py:166`, `compare_official_result` |
| Disk archive write/read | `f1_dashboard/archive.py:67`, `save_snapshot`; line 96, `load_snapshots` |
| Provider responses and immutable capture | `f1_dashboard/event_sources.py`, `PublicSources`, `Capture`, `publish` |
| Public event assembly and status | `f1_dashboard/event_ingestion.py`, `Weekend`, `status_for` |
| Sealed provider forecast/result versions | `f1_dashboard/event_records.py`, `seal_prospective`, `reconcile`, `performance` |
| Original M2 handoff pipeline | `modelling/collect_m2_history.py`, `build_training_table.py`, `build_lap_table.py` |
| Separate earlier M3 integration interface | `modelling/integration_adapter.py`; not the primary academic inference route |
| Current UI acceptance tests | `tests/test_app.py` |
| Real rebuild/inference/cutoff/support tests | `tests/test_historical_experiments.py` |
| Source checkout integrity | `tests/test_academic_source_integrity.py` |
| Provider parsing, revisions and long paths | `tests/test_event_ingestion.py` |

### Two inference excerpts to understand

Podium, in `_render_podium`:

```python
inference = podium_inputs(combined, stage)
ranking['model_score'] = model.predict_proba(inference)[:, 1]
picks = ranking.sort_values(
    ['model_score', 'driver_number'], ascending=[False, True]
).head(3)
```

Explain: validate and select feature columns; obtain positive-class scores from the trained pipeline; choose top three with a deterministic tie break. The inference function for event packets explicitly finds the positive class using `model.classes_`.

Lap, in `_render_lap`:

```python
inputs = lap_input(support, circuit, compound, age, temperature, joint=joint)
seconds = float(model.predict(inputs)[0])
st.metric('Predicted practice lap', f'{seconds:.3f} s')
```

Explain: validate training support; create a one-row dataframe in the required feature order; use the saved preprocessing+regression pipeline; display the first prediction in seconds. Three decimal places are display precision, not proof of millisecond accuracy.

## 14. Files inside each model package

`modelling/artifacts/academic_v1/post_qualifying/`, `post_grid/` and `lap/` contain local rebuilt packages.

- `model.joblib`: fitted preprocessing+estimator.
- `metadata.json`: schema, features, splits, selected settings, metrics, dependency versions and hashes.
- `validation_predictions.csv`, `test_predictions.csv`: recorded outputs and evaluation data.
- RF `inputs.csv` and `labels.csv`: separate feature/identity and outcome tables.
- RF `matched_rank_only.joblib`: matched comparator.
- `supplemental_evaluation.json`: deeper comparisons and support summaries.
- Lap `joint_support.json`: observed training combinations/ranges.
- Lap `lap_cohort_review.csv`: includes the slow-for-review flag for audit.

Generated binaries are ignored by Git and rebuilt from trusted project sources. Dependency installation may need internet; academic training uses the included historical snapshot. Do not run unfamiliar downloaded joblib files: deserialization is for trusted local artifacts.

`delivery/HELD_OUT_RESULTS.json` is the frozen results record, not the model used to produce new predictions. `delivery/SUPPLEMENTAL_EVALUATION.json` contains detailed frozen comparisons.

## 15. Five-minute live demonstration

### 0:00-0:35: Shayan

Say the short introduction in section 1. Point to the four menus and identify the two trained tasks. Say local Streamlit is the agreed delivery format.

### 0:35-1:15: Mahrukh

Explain sources, driver/lap rows and chronology. Point to the input table: qualifying rank is not the race result; weather and practice are pre-race session features. Explain outcome labels are separate.

### 1:15-2:15: Shayan

1. Podium prediction -> Prediction inputs: Historical race.
2. Prediction stage: Post-qualifying; Historical race: 2024-dutch.
3. Scroll to Predict podium and click.
4. Show Norris, Verstappen and Piastri; explain no finishing order.
5. Expand Driver scores and archived actual podium: 2 / 3, actual Norris/Verstappen/Leclerc.
6. Change stage to Post-grid, keep same race and predict again. Scores change, set can remain unchanged.

### 2:15-3:10: Ahmad

Explain 300-tree RF, median imputation and the chronological split. State 1.80 vs 1.70 mean overlap across ten test races. Acknowledge the small gain and uncalibrated scores.

### 3:10-4:10: Ahmad, with Shayan operating if useful

1. Lap-time prediction -> Austin -> HARD -> age 1 -> temperature 37.90 C.
2. Predict lap time: about 99.189 s / 01:39.189.
3. Age 2, default temperature 38.15 C -> predict: about 99.332 s.
4. Explain both age and temperature changed, so the difference does not isolate a tyre-age effect.
5. Explain full-cohort MAE 2.72 s and circuit baseline 2.44 s; current form's joint-support restriction.

### 4:10-5:00: Mahrukh / all

Open Forecast archive. Enable Show fictional archive example only to demonstrate the explicitly fictional seed, its timestamps and 2/3 comparison. Show JSON export. Explain actual source-backed pre-race records are a separate workflow. Open About the models to show limitations and summarize what was learned. Do not spend the main demo waiting on external providers.

If asked for another test example: choose `2024-singapore` (3/3) or `2024-qatar` (1/3). Also know Sao Paulo is 0/3. Honest failed examples show why aggregate evaluation matters.

## 16. Viva questions and defensible answers

1. **What problem do you solve?** We make archived race/session data usable for two predictive tasks and present model results with evaluation context in an interactive interface.
2. **Who is the user?** F1 viewers and student analysts exploring podium membership and clean practice-lap estimates; this is an academic analytics tool, not a professional strategy guarantee.
3. **Why is it AI rather than a dashboard?** Predictions depend on fitted RF/LR models learned from examples; the dashboard is the user interface to those models.
4. **How many models?** Two algorithm families and three primary saved estimators: two RF stages and one LR. Additional baselines/legacy research models exist separately.
5. **Which algorithm predicts what?** RF predicts binary driver podium membership then selects top three; LR predicts lap duration.
6. **Did you implement the algorithms from scratch?** No. We used scikit-learn and implemented the data, preprocessing, experimental design, evaluation and application around it.
7. **What is a feature?** A predictor such as qualifying gap or track temperature. Actual finish/podium is a target, not a predictor.
8. **What does 2/3 mean?** Two selected driver identities intersect the three actual podium identities for this race. It is not two correctly ordered finishing positions.
9. **Is 2/3 the model's accuracy?** It is the overlap for that example. Overall we report mean hits/race and other metrics across all ten test weekends.
10. **Why no ordinary accuracy?** Non-podium drivers are the majority; predicting everyone negative can look accurate while choosing nobody useful. Top-three overlap directly matches the use case.
11. **Why not just pick qualifying top three?** We compare against that rule and a matched rank-only RF. The rich model gained only one correct selection in ten test races; improvement is modest.
12. **Why can the post-grid picks be the same?** Extra inputs can change scores without changing which three scores are largest. A stage does not need different picks to be a separate model.
13. **Does the grid always help?** No. In this small experiment an ablation without grid reached 1.90 hits/race on the post-grid roster. Do not claim causal or guaranteed benefit.
14. **How does RF learn?** Decision-tree splits separate podium and non-podium examples; the forest combines many diverse trees. Validation controls depth and leaf size.
15. **Why impute?** RF inputs may have missing pace or ranks; train-only median imputation plus missingness indicators provides consistent handling.
16. **Does missing practice block RF?** Not in the saved historical pipeline; missing values use fitted imputation. Prospective supplied practice values still need provenance.
17. **How do you handle pit-lane starts?** Separate binary flag and missing numeric grid slot, with source notes reconciled. We do not treat pit-lane zero as an ordinary grid rank.
18. **What is train/test leakage?** Outcome/future/test-derived information contaminating model training or inputs. We separate feature columns, group weekends, split chronologically and fit preprocessing only on training.
19. **Why select Dutch 2024 if it already happened?** It is a held-out historical replay. Known outcomes let us assess a model trained on earlier data, using archived pre-race inputs.
20. **Were all 2024 races unseen by development?** No. Early 2024 is validation and influences settings. Late-2024 test races are held out from fitting/model selection. The UI labels the split.
21. **Did you forecast 2026 before a race?** We have a saved Qatar 2026 sensitivity scenario with disputed temperature evidence. We do not claim it as a verified prospective forecast. The registered Sheet tasks do not explicitly require 2026.
22. **Why not use race results as an input?** That would reveal the answer and invalidate forecasting. Results are used to form training labels and later evaluate predictions.
23. **Does 99.189 s mean that lap actually happened?** No. It is the regression output for those inputs; individual correctness requires comparison with an observed eligible lap. Three decimals are formatting.
24. **What is the LR equation?** An intercept plus fitted coefficients for encoded circuit/compound and scaled numerical features, including age squared in the selected design.
25. **Why is quadratic age still linear regression?** The estimator is linear in coefficients, although a supplied feature is age squared.
26. **Why scale?** It gives numeric inputs a consistent training-based scale and can help numerical conditioning. It does not remove units from the displayed target.
27. **Why encode compound instead of SOFT=1/MEDIUM=2/HARD=3?** One-hot encoding avoids imposing a single equally spaced numeric ordering on categories.
28. **Why is circuit included?** Circuit lengths/layouts strongly affect lap duration; the same tyre/weather inputs at different circuits need different base levels.
29. **Why not driver input?** The registered four-input academic interface omits driver effects. That simplifies usage but limits accuracy; we do not claim a driver-specific estimate.
30. **What is MAE?** Average absolute prediction error in seconds on the specified evaluation rows.
31. **Is the model accurate to within 2.72 seconds?** Not guaranteed. That is average test absolute error; individual errors can be larger.
32. **Why did the baseline beat LR?** The four inputs miss fuel/driver/track evolution and train/test conditions shift. Circuit means are a strong baseline; LR overpredicts overall. This is a measured limitation, not something to hide.
33. **Why does high R-squared coexist with that failure?** Pooled R-squared credits differences between circuits. The circuit mean can have higher R-squared and lower error; R-squared is not percent accuracy.
34. **What does the 36-lap subset mean?** The UI's feature-only support policy accepts 36/983 test rows. It has lower MAE on those same rows, but only across three circuits, so generalization is limited.
35. **Why reject unsupported temperatures?** Avoid presenting untested extrapolation as supported inference. Training support is not a physical limit on F1 temperatures.
36. **How do you save the model?** joblib saves preprocessing+estimator; metadata records versions, features, hashes, groups and metrics. The app checks and reloads it.
37. **Does clicking Predict train the model?** No. Training is an offline build command; clicking Predict runs inference only.
38. **Why fixed seed? Are outputs identical everywhere?** A fixed seed helps repeatability, but numerical kernels/compression can still differ across machines. LR tests allow tightly bounded metric drift; each local package's own file hashes and saved prediction parity remain checked.
39. **Why use a hash?** Detect changed model/source bytes. It does not authenticate truth or confer reviewer approval.
40. **What if a model file is missing?** The screen shows a clear unavailable/rebuild message rather than falling back to a formula and pretending it is ML.
41. **What does the archive prove?** Actual records can retain input/cutoff/creation/model identity. The fictional seed proves UI behavior only, not a real-event prediction.
42. **Do you automatically know every current race?** No. Public checks are request-driven and provider availability varies; historical inference uses packaged sources offline after setup.
43. **Is production UNAPPROVED a failure of the main ML?** It is a separate Contract v2 integration/reviewer workflow. The tested academic inference runs independently. Do not misrepresent either status.
44. **How is the output useful?** It lets users explore model associations and compare prediction performance under declared scope, rather than offering certainty about a race.
45. **What would you improve?** Collect more seasons with consistent evidence, investigate fuel/driver/stint context, validate broader support, improve calibration, compare more models, and test future seasons prospectively. Future work is not a claim of current implementation.

## 17. Prepare for small live code changes

Practice these on a scratch copy or member branch, not on the only submission copy minutes before the demo:

- Change a display heading or caption: `ui.hero` calls in `historical_page.py`; prediction behavior remains unchanged.
- Add an input-unit explanation: the input captions in `_render_podium` or `_render_lap`.
- Show a new held-out race: change the dropdown selection, not the dataset or model.
- Add a score visualization: inside `_render_podium`, after `ranking` is created. Label it as uncalibrated scores and preserve unordered picks.
- Explain or tighten a numeric validation rule: `academic_inputs.podium_inputs` or `lap_support.lap_rejection_reasons`, then run its tests. Do not silently expand trained support.
- Change RF depth or tree count experimentally: `forest` / the candidate list, then retrain and evaluate separately. Editing the training constructor does not alter already saved joblib models.
- Explain how to change the selected number of drivers: selection and evaluation assumptions currently require three. Changing only `.head(3)` would make the UI disagree with the registered task and archive validation; do not claim one-line completeness.

If an untested change is requested, state what else it affects. Do not change frozen metrics to make an experiment appear to pass.

## 18. Commands and troubleshooting

Run PowerShell in the AI-Project root. All Git/GitHub commands remain the user's responsibility; none are needed for this study guide.

Normal launch:

```powershell
& ".\.venv\Scripts\python.exe" -m streamlit run app.py
```

Model reload check:

```powershell
& ".\.venv\Scripts\python.exe" -m modelling.historical_experiments --verify
```

If models are absent, build before the demo (not while people wait):

```powershell
& ".\.venv\Scripts\python.exe" -m modelling.historical_experiments
& ".\.venv\Scripts\python.exe" -m modelling.historical_experiments --verify
```

Environment on a new laptop: use the README / `delivery/setup_models.cmd` with Python 3.14 and the pinned `requirements-models.txt`. Do not copy the Windows `.venv` between laptops.

The latest cleanup verification observed 266 passed, 22 subtests passed, one skipped and three deselected. The three deselected source-checkout tests execute Git and were reserved for the user; they passed in an earlier run, not rerun during cleanup. The skip needs the optional legacy rank-only artifact. Earlier before cleanup the user observed 268 passed plus 22 subtests and one skipped; do not add counts from overlapping runs or claim a fresh all-tests result from separate checkpoints.

Full suite for the user to run (includes Git checkout tests):

```powershell
$testFolder = Join-Path (Get-Location) ("modelling\.test-work\demo-check-" + [guid]::NewGuid().ToString("N"))
& ".\.venv\Scripts\python.exe" -m pytest -q -rs -p no:cacheprovider --basetemp $testFolder
```

Common problems:

- Old sidebar or `footer()` unexpected `scope`: Ctrl+C in the Streamlit terminal, restart the app, then Ctrl+Shift+R in the browser. A live Python process can retain an older imported module.
- No model files: rebuild with the command above, using the pinned environment.
- Snapshot hash mismatch: preserve the evidence check; investigate bytes/line endings. Do not edit expected hashes to pass.
- No write access to old pytest temp directory: use a unique `--basetemp` as above.
- Browser cannot open localhost: keep the Streamlit terminal running; use the Local URL it prints.
- Forecast archive empty: accurate if no real record exists; optionally tick the clearly labeled fictional example for the UI demonstration.
- Live provider fails: show the failure accurately and proceed with the already working historical tasks; do not invent a forecast.
- Different scores after historical edits: normal counterfactual behavior. The comparison still uses the original archived result and cannot prove the edited scenario happened.

## 19. Last rehearsal: what every member must answer without notes

1. State the two tasks, algorithms, features and targets.
2. Explain train/validation/test and why whole weekends stay together.
3. Explain how `.fit` differs from `.predict` and point to both in code.
4. State 1.80/3 RF overlap and 2.72 s LR MAE with the correct cohorts/baselines.
5. Explain unordered picks and uncalibrated scores.
6. Explain why 36 supported test laps is a limitation.
7. Explain that historical replay is not a saved pre-race 2024 forecast.
8. Run the Dutch and Austin demonstrations smoothly.
9. Point to your main contribution and explain one teammate's path end to end.
10. State one failed case, one limitation and one sensible future improvement.

The objective is understanding, not memorizing an impressive-sounding script. An honest explanation of a weak baseline comparison is stronger than a false claim of perfect prediction.

## 20. Prepare directly against the official rubric

Source: `../Rubrics_SoftwareCategory.pdf`, two pages. Section marks below follow the printed headings; the stated total is 135. The Streamlit subsection's listed checkpoints total more than its printed 20-mark heading, so do not create your own revised total. The instructor's clarification accepts local Streamlit and waives Community Cloud hosting.

### 1. Problem definition: 6 marks

Checkpoints: specific real-world problem (2), identified user/practical need (2), clear inputs/outputs/objectives (2).

Say: "F1 viewers and student analysts need an accessible way to explore how pre-race performance relates to podium membership, and how circuit, tyre use and track temperature relate to clean practice-lap duration. APEX turns structured historical data into interactive model predictions and measured evaluation."

Name the two tasks and outputs. Identify the intended user, not just a list of technologies. Do not claim a professional team adopted the tool or that its forecasts guarantee decisions. Shayan opens; all three must be able to state the problem.

### 2. Dataset and preprocessing: 8 marks

Checkpoints: source/relevance (2), features/targets (2), preprocessing implementation (2), correct split/leakage prevention (2).

Mahrukh should trace source snapshot -> driver/lap rows -> feature/target columns -> cleaning -> time splits. Explain the final F1Archive/official-grid source route separately from the original OpenF1/Jolpica/FIA handoff. Name 46 podium weekends, 919/918 stage rows, and 4,126 retained modelling laps. Explain train-only RF median imputation; LR one-hot encoding and scaling; and no future weather joining.

Open `historical_data.py` (`Q_FEATURES`, `practice_rows`, `podium_rows`, `build_tables`) and `historical_experiments.py` (`split_races`, `forest`, `regression`). A random row split or fitting preprocessing on all data would undermine this category.

### 3. Algorithm understanding: 20 marks

Checkpoints: working (5), problem-specific selection justification (5), parameters/architecture/input-output (10).

Everyone must explain RF trees, diversity, aggregation, 300 trees, random seed, depth/leaf settings, positive-class score and top-three selection. For LR, explain least squares, coefficients, one-hot circuit/compound inputs, scaled numeric inputs, and the quadratic age feature. LR minimizes squared residuals during fitting; MAE is used for candidate selection/evaluation.

Justification must connect to the actual task: RF captures nonlinear tabular relationships; LR is an interpretable continuous-output baseline. Saying "these are popular AI algorithms" is insufficient. Open `forest`, `train_rf`, `regression`, `train_lr`, plus saved `metadata.json` for selected settings.

### 4. Model implementation: 15 marks

Checkpoints: complete pipeline (5), correct implementation/execution (5), consistent preprocessing at inference (2), actual predictions rather than hardcoded output (3).

Trace `.fit` in the build code, `joblib.dump`, `load_artifact` and `.predict_proba`/`.predict` in `historical_page.py`. Show that preprocessing and estimator are saved together. The default prediction screen must execute the trained model. The Dutch and Austin demonstration values are reproducible model outputs, not values inserted into the display.

The fictional archive sample is explicitly not evidence for these three inference marks. Showing only a result screenshot is also weaker than pressing Predict and tracing the code.

### 5. Model evaluation: 12 marks

Checkpoints: appropriate metrics (3), unseen test data (3), quantitative results/visualizations (3), error analysis/interpretation (3).

Ahmad should explain why top-three overlap matches the podium use case and why seconds-based MAE/RMSE match lap regression. State held-out 2024 test events and show the report's numerical tables, per-race comparison, model-score table and About the models summaries.

Know 1.80/3 versus 1.70/3 and 2.721 s versus 2.438 s. Explain the 36/983 subset and include a failure, for example Sao Paulo 0/3 or the Lusail lap temperature shift. Do not interpret R-squared as accuracy, 2/3 as overall performance, or MAE as a guaranteed bound.

The rubric assesses interpretation and evaluation quality; it does not state that imperfect prediction or losing to a baseline automatically fails the project. It also does not guarantee full credit merely because metrics exist.

### 6. Streamlit application: printed heading 20 marks

Checkpoints include actual model integration, useful input interface, correct output, validation/error handling, an end-to-end flow and cloud hosting. Local execution is accepted under the instructor's clarification.

Shayan demonstrates Podium prediction -> Historical race -> stage/race -> Predict podium -> picks and result comparison; then Lap-time prediction -> four inputs -> Predict lap time -> seconds and error context. Explain scope and validate inputs. Show the honest archive empty state or labeled fictional example, not invented records.

The four-menu cleanup reduces confusion between fitted models and old synthetic formulas. Missing models must report an error instead of inventing a prediction. Restart Streamlit after shared Python UI modules change. Keep the instructor's hosting clarification available.

### 7. Testing and reliability: 12 marks

Checkpoints: representative inputs (3), invalid/boundary cases (2), testing evidence (5), consistent outputs (2).

Show the exact latest test summary rather than an approximate remembered number. Cleanup verification: 266 passed, 22 subtests passed, one skipped, three Git-running tests deselected. Explain the skip and deselections; do not describe them as completed coverage in that run. The user can run the full suite before the demo with a unique temporary directory.

Point to `tests/test_app.py` for default actual inference, missing-model fail-closed behavior, invalid JSON, archive empty state/corruption and fictional opt-in. Point to `tests/test_historical_experiments.py` for rebuild/parity, split boundaries, support limits, tamper rejection, packet cutoffs, and source/result separation. Normal inputs plus one invalid/boundary example are stronger evidence than saying "it works."

### 8. Individual viva: 10 marks

Checkpoints: algorithm/role explanation (3), tracing input through preprocessing/prediction (3), technical questions (4).

Each member should independently trace a lap input through encoding/scaling/model/output, and a podium row through feature validation/imputation/RF/top-three selection. Everyone should know `.fit` versus `.predict`, X versus y, splits, missing inputs, one baseline, one limitation and one actual code path.

Do not answer every question with "the other member did that." Give credit to the teammate while explaining the work yourself.

### 9. Live modification: 10 marks

Checkpoint: independent coding ability and runtime changes.

Practice changing a caption or input explanation and showing the updated app. Practice locating validation rules and describing the tests that should follow a change. Know that changing training parameters requires retraining before saved model outputs change. Do not edit expected metrics or bypass integrity checks to make an answer appear correct.

If asked for a larger change, explain all affected paths. For example changing the number of podium picks affects selection, metrics, archive validation and the registered task; changing one `.head(3)` is not a complete implementation.

### 10. Report, code and presentation: 12 marks

Checkpoints: complete report/methodology (3), organized/runnable code (3), technical presentation/results (5), complete deliverables (1).

Have the final report, slides, architecture diagram, evaluation evidence, pinned requirements and launch/setup instructions available. Align the spoken demo with the current navigation. Existing screenshots may show the older labels; record fresh exhibition footage and refresh the final ZIP after cleanup. The current study guide is an additional preparation document, not a replacement for the report.

The group submits one ZIP through GCR. Confirm the correct assignment and submission status; preparing a ZIP is not the same as submitting it. Keep unrelated backups, credentials and virtual environments out of the package.

### 11. Overall technical demonstration: 10 marks

Checkpoints: working ML solution (5), independently explained implementation decisions (5).

Run both tasks from inputs to results and connect each visible action to its code. Explain why the model choices, group/time split and conservative support policy were chosen. Show the model actually running, rather than spending the demo browsing raw JSON or waiting for remote providers.

### Printed deduction rules

- Submission guidelines not followed: minus 2.
- Any mandatory deliverable missing: minus 20%.
- Application not working live: minus 20%.
- Use case does not meet project-statement instructions: minus 30%.
- Unjustified scope: minus 30%.
- Each group member must bring a laptop with the project running in parallel; failure carries a 20% deduction.

Treat the per-member laptop rule seriously: check all three machines before arriving. The teacher's Sheet clarification makes the registered two-model scope the reference, not an added requirement for a verified 2026 live forecast. Be truthful about historical evaluation and supporting research pathways.

### Rehearsal order by rubric

1. One minute: problem/users, inputs/outputs, algorithm mapping (all three).
2. Two minutes: sources, rows/features/targets, cleaning and chronological split (Mahrukh leads).
3. Three minutes: RF/LR internals, training parameters, encoding/scaling/imputation (Ahmad leads).
4. Three minutes: actual UI inference and code trace (Shayan leads).
5. Two minutes: metrics/baselines, one failure, limitations (all three).
6. Rotate: each person answers a question and makes a small code change without relying on the others.

These are preparation targets, not a predicted mark allocation. Full credit depends on the evaluator observing and assessing the checkpoints.
