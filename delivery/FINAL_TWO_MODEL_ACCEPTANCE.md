# Final two-model acceptance

**AI2002 APEX** · Windows CPU · 28 November 2026 · `integration/final-ai2002`

## A. Full-feature Random Forest · passed

Both stage-specific classifiers trained on 22 races, tuned on 14 and tested on 10. Coverage is 46 completed 2023–2024 weekends, with 919 post-qualifying and 918 post-grid entrant rows. Inputs are qualifying rank/gap, practice gap, and air temperature, track temperature and rainfall from both sessions. Post-grid adds the official grid slot or named pit-lane disposition. Thirty-four pit starters retain a null grid slot and a separate flag. No race result field was supplied to either estimator.

| Held-out model | Correct picks/race | Exact 3/3 | AP | Brier | Precision / recall / F1 at 3 |
|---|---|---|---|---|---|
| Post-qualifying richer RF | 1.80 | 10% | 0.5955 | 0.08219 | 0.600 / 0.600 / 0.600 |
| Post-qualifying matched rank-only RF | 1.70 | 0% | 0.5977 | 0.08151 | 0.567 / 0.567 / 0.567 |
| Post-grid richer RF | 1.80 | 10% | 0.6184 | 0.08041 | 0.600 / 0.600 / 0.600 |
| Post-grid matched rank-only RF | 1.70 | 0% | 0.5977 | 0.08144 | 0.567 / 0.567 / 0.567 |
| Qualifying-top-three and applicable grid-top-three rules | 1.70 | 0% | — | — | 0.567 / 0.567 / 0.567 |

Each model issues three picks per race. The richer forests each matched one additional finisher over all ten races. The post-qualifying RF did slightly worse on AP and Brier, and the post-grid RF did slightly better. Ten test weekends leave general superiority uncertain. The original, distinct 12-race rank-only model was also rebuilt from the existing FIA evidence cache and reproduced 1.667 hits/race on its own three test races. The new archive agreed with all 12 podium label sets in the original M2 handoff.

Artifacts are `modelling/artifacts/academic_v1/{post_qualifying,post_grid}/model.joblib`. Each folder includes a matched rank-only artifact, metadata, per-race evaluation, feature and label tables, and validation/test predictions. [Feature contracts](../modelling/HISTORICAL_EXPERIMENTS.md) · [Detailed results](HELD_OUT_RESULTS.json)

## B. Real historical Linear Regression · passed

The model uses circuit, dry compound, tyre age including prior use, and same-session track temperature observed at or before lap start within 300 seconds. The raw archived timing filters pit entry and exit, deletion records, non-clear track, incomplete timing and boundary exceptions. An explicit pace-cohort rule flags 2,927 of 7,053 eligible candidates. The resulting 4,126 retained laps span 40 weekends. Fit on 1,928 laps from 19 weekends, chose the age basis on validation, and scored 983 laps from nine repeated test circuits. Validation separately records 344 unseen-circuit laps across three circuits.

| Held-out estimator | MAE | RMSE | R² | Median absolute error | Signed bias |
|---|---|---|---|---|---|
| LR | 2.721 s | 3.525 s | 0.843 | 2.126 s | +2.489 s |
| Training circuit mean | 2.438 s | 3.031 s | 0.884 | 2.142 s | +2.283 s |
| Training global mean | 7.257 s | 8.926 s | −0.006 | 7.207 s | −0.691 s |

LR trailed the training circuit mean on MAE, RMSE and R². The pooled 90th-percentile absolute error was 6.60 s. Circuit and compound breakdowns are in the report and detailed evaluation. Artifact `modelling/artifacts/academic_v1/lap/model.joblib` ships with metadata, input contract, cohort review and validation/test predictions. The original 2,116-candidate v2 handoff remains quarantined. [Detailed results](HELD_OUT_RESULTS.json)

## C. Streamlit inference · passed

**Experimental podium stages** runs the fitted saved forests on editable historical input tables. **Experimental lap regression** runs the fitted saved estimator with supported input bounds, displays seconds and mm:ss.sss, and presents measured error context. Browser screenshots show fitted outputs. AppTest exercised both podium stages, changed the circuit and tyre age in the lap workflow, and verified hash failures stop inference. M1’s existing dashboard pages and the original rank-only replay remain available. Production approval is still required. [Screenshots](screenshots/) · [Demo walkthrough](DEMO_WALKTHROUGH.md)

## D. Tests · passed

| Verification | Observed result |
|---|---|
| `python -m pytest tests -q` | 52 passed and 22 subtests passed, including four added historical tests |
| `python -m pytest modelling -o testpaths= -q` | 181 passed, including M3 model/adapter and M2 verification tests |
| `python modelling/verify_m2.py` | Passed with zero findings |
| Separate-process saved package verification | Validation/test prediction parity across all three packages |
| Hash/feature/split checks | Source and artifact hashes checked, stage feature lists verified, no labels in model inputs, no cross-split weekend overlap |
| Browser smoke | Captured real Random Forest and Linear Regression predictions |
| `git diff --check` | Passed |

An initial dashboard test caught a regression in the Integration status copy that hid the original replay’s exact name. The name was restored and the suite passed. An initial legacy rebuild pointed to a directory outside its guarded namespace. The retry used the dedicated development namespace and passed.

## E. Fresh-clone rebuild · verified with working-tree source overlay

Created a separate local clone on the same branch and installed the pinned requirements into a fresh Windows CPython 3.14.7 environment. The new source and snapshot were overlaid because this delivery is uncommitted. The clone had no earlier model artifacts or personal source caches. Both RF stages and LR rebuilt from the overlaid repository snapshot and passed fresh-process parity in the clone. A separate output build in the main checkout also passed. Exported estimator and CSV digests and evaluation metrics matched across all three builds.

The new workflows do not download data during training or inference. Public OpenF1 and official live-timing probes returned HTTP 401, so the reproducible source snapshot uses F1Archive history and the official Formula 1 starting-grid archive. [Data and rebuild contract](../modelling/HISTORICAL_EXPERIMENTS.md)

## F. Submission files · ready for team review

The editable Word report and seven-slide PowerPoint reopened successfully. The bundle includes the architecture diagram, comparative tables, documented dataset schemas, two browser screenshots and a timed three-speaker demo. The Markdown sources and export script are included. [Word report](AI2002_APEX_Final_Report.docx) · [PowerPoint](AI2002_APEX_Presentation.pptx) · [Export instructions](EXPORT.md)

## G. Remaining requirements

- Course requirements. The official brief and rubric were absent from the checkout. Confirm team details, cover page, upload rules and whether PDF is required.
- Release requirements. Establish real publication and revision cutoffs, reviewed roster and identity, clean-lap eligibility and point-in-time source provenance for all required Contract v2 fields. Obtain authorized reviewer signoff and complete the separate release process.
- Evaluation limits. The RF test has ten races and uncalibrated scores. The LR test covers repeated circuits and a dry clean pace cohort. Its source publication guarantees and individual prediction coverage remain unverified.

## H. Exact next team action

From this branch run the [Windows setup and verification commands](../README.md), launch Streamlit, and rehearse the [five-minute demo](DEMO_WALKTHROUGH.md). Then confirm the course’s upload format and team details, review the exported files and submit the project bundle. The working tree has no agent commits, pushes, merges or branch switches.
