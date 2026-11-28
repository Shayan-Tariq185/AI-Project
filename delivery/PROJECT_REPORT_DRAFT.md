# AI2002 F1 Race Prediction and Analytics Dashboard — Project Report Draft

## Problem and objectives

The project explores whether pre-race qualifying information can support podium picks and whether practice-session information can support lap-time estimation. It also delivers an interactive Streamlit dashboard that makes the task, model state and limitations visible. The project brief/rubric was not available in the repository, so this draft reflects implemented contracts and evidence rather than assumed grading requirements.

## Data and preparation

The podium experiment uses 12 completed 2024 Grand Prix weekends: 239 driver-race rows and 36 podium-positive labels. Qualifying classifications and race podiums are cross-checked against official FIA documents whose PDF digests are recorded in `modelling/data/handoffs_2024/audit/fia_document_index.csv`. Qualifying features and podium labels remain separate tables, joined by race and driver identity. Unclassified entrants retain a missing qualifying rank and receive a separate indicator for model use. There are no imputed practice or weather features.

The FIA PDF preparation command downloads only indexed qualifying and race documents, checks exact SHA-256 values and extracts layout text to an external user cache. It does not confer historical point-in-time availability or approval. Lap candidates remain quarantined; the available evidence is insufficient to certify historical lap-start feature availability, all valid targets, stint/tyre-age state and clean-lap eligibility together.

## Algorithms and evaluation

The actual podium estimator is `sklearn.ensemble.RandomForestClassifier` with 200 trees, depth 4, minimum leaf size 3, seed 42 and one worker. Its only inputs are qualifying position and an explicit unclassified indicator. It excludes grids, final positions and all target/outcome fields. The chronology-preserving split assigns 7 weekends to train, 2 to validation and 3 to held-out test. Model parameters are fixed; the test set was not used for tuning. Final fitting uses train plus validation, excluding test weekends.

Previously measured held-out results are 1.6667 correct podium picks out of three per race, equal to the qualifying top-three baseline (also 1.6667); average precision is 0.7056 and Brier score is 0.07864. There were no exact 3/3 weekends. These results are retrospective development metrics, not proof of a deployable forecast or superiority. Saved-estimator parity was checked on held-out rows as documented in `modelling/EXPERIMENTAL_WORKING_APP_REPORT.md`.

No real lap-time LinearRegression has been fit or evaluated. Existing lap UI estimates are explicitly demo-only; no lap regression metrics are claimed.

## Application and testing

Streamlit retains the M1 demo forecast, archive and lap estimator. An independent historical experimental podium workspace uses the saved development RF and supports historical replay or user-provided qualifying order. It keeps actual results separate from inference inputs, labels non-held-out versus held-out replays, and errors if the experimental artifact cannot be loaded. The approved production bridge continues to discover only approved Contract v2 artifacts and needs reviewed context.

The actual tests run for this delivery and their results are listed in the root `FINAL_SUBMISSION_CHECKLIST.md`; test commands are in README. The environment lacked the `pypdf` dependency at final validation, which prevents the newly documented source-download/rebuild path from being executed in this checkout until dependencies are installed. Do not interpret the previously saved ignored artifact as evidence of fresh-checkout reproducibility.

## Limitations and conclusion

The project has a genuine, runnable historical RF inference route after artifact rebuild, alongside demo pages. It is not a live upcoming-race service and has no approved production model. Strict Contract v2 gates remain fail-closed because historical feature publication/roster availability attestations and dated review are absent. Real lap regression remains incomplete because the candidate rows do not jointly prove feature timing and valid target/clean-lap provenance. The next milestone is to complete a clean checkout rebuild and presentation, then obtain only the specific missing evidence/owner approvals required for any production stage.
