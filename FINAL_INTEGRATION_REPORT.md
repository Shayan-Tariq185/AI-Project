# Final Integration Report — AI2002 F1 Dashboard

This report records the original rank-only integration milestone. The subsequent two-model delivery, current test results and remaining production requirements are in [Final Two-Model Acceptance](delivery/FINAL_TWO_MODEL_ACCEPTANCE.md).

**Branch:** `integration/final-ai2002` · **Base:** fetched latest `origin/dev` (`d067d55`, 2026-11-14)
**Source preserved:** The original worktree remained on `m3-modelling`; source uncommitted changes were read/copied selectively and left intact. No commit, push or merge was performed.

## Integration result

The integrated app retains the latest M1 APEX visual system, forecast/archive/lap demo pages, Integration status workspace, `m3_bridge` subprocess path, `model_worker`, and M1 tests. It adds a single **Experimental podium replay** nav route rendered in a separate `f1_dashboard/experimental_page.py` module. That module is imported only when the experimental route is selected, preserving M1's lightweight demo/status startup. The route uses the existing hash-checking `development_inference` loader and actual sklearn estimator for both held-out historical replay and custom qualifying-order predictions. The M1 shared hero/layout is reused. Sidebar and Integration status copy distinguish demo, experimental and approved production behavior.

The source branch's older `app.py`/navigation was not copied over M1. In particular, the newer M1 `ui.py`, `m3_bridge.py`, `model_worker.py`, `demo.py`, Integration status route and their tests were retained; source `real_models.py` was added separately for fail-closed status tests. The only M1-owned edits are adding the nav route, updating the Integration status notice to clarify the production boundary, and correcting the sidebar's outdated “no trained models” sentence.

M2/M3 modelling code, tracked data/lineage/evidence packages, tests, source reports and the final delivery folder were copied from the source branch. Relevant uncommitted source changes were also migrated: the public FIA PDF preparation helper and focused tests, pypdf dependency pins, README setup/rebuild instructions, report, presentation outline, walkthrough and checklist. No source `.git`, environments, caches, scratch data or secrets were copied. A local ignored development artifact was copied only to enable initial integration smoke; the training command then reran and regenerated the package. The artifact remains under ignored `modelling/artifacts/development/`; production discovery remains limited to Contract v2 production paths and still reports missing/unapproved artifacts.

## Data and model

Verified/rebuilt dataset counts: **12 race weekends, 239 driver rows, 36 FIA-corroborated podium labels**; 2,116 lap candidate examples remain quarantined. The RF uses qualifying rank plus an explicit unclassified indicator, with final grid and race outcome excluded from inference features. It uses a chronological 7/2/3 whole-weekend split, train-only fitting, then refits on train+validation; the test weekends remain held out.

The integrated rebuild reproduced real held-out metrics: **1.6667 correct podium picks per race**, matching the qualifying top-three baseline at **1.6667**; average precision **0.7056**; Brier score **0.07864**. The model does not establish superiority, calibration, point-in-time availability or production readiness. No genuine historical LR model or LR metrics exist; the lap UI stays demo-only.

The integration environment downloaded 24 FIA qualifying/race PDFs from the tracked official source index into a new external Local AppData cache, verified each SHA-256 digest, extracted text using the pinned `pypdf==7.2.0`, and reran training successfully. The final package is at `modelling/artifacts/development/podium_2024_qualifying/` (ignored local output) and loaded in the fresh integration environment for held-out prediction. Once rebuilt, app inference reads only checked-in race tables and local artifact; it needs no network, ZIP, `m2-work`, or TEMP evidence cache.

## Application behavior and protections

- M1 forecast/archive/lap demos remain unchanged in behavior and continue to label synthetic inputs/results. A small M1 sidebar wording update now identifies the separate experimental workspace instead of saying no trained models are connected.
- M1 Integration status remains in navigation and continues using its production artifact status boundary and subprocess bridge. UI wording now clarifies that production is unavailable while the experimental workspace is separate.
- Historical RF replay labels test races held out and train/validation races non-held-out. Actual podium labels are used only in a post-prediction comparison, never as model features.
- Custom CSV input validates driver identities/ranks and feeds the persisted RandomForestClassifier `predict_proba`; no formula fallback exists.
- Missing/corrupt experimental artifact yields an error plus rebuild commands. There is no fallback to production or demo predictions.
- Production v2 validators and artifact paths were not weakened. Contract v2 remains unapproved; no auto-approval was run.

## Tests and verification

- Pinned integrated environment install (`requirements-models.txt`, Python 3.14.7): **completed**.
- Official FIA downloader: **24 source PDFs hash-verified and text-extracted**.
- Experimental training command: **passed**, generated package with reload parity, and reproduced prior test metrics.
- Dashboard/M1 tests: **48 passed, 22 subtests passed**.
- Development inference and real-model status tests: **12 passed**.
- New experimental AppTests: **3 passed** (actual held-out race callback, custom order callback with fitted sklearn test model, unavailable artifact behavior).
- Full M2/M3 modeling suite: **156 passed** in the source modelling environment and **156 passed in the new integrated venv** (204.06 seconds); includes M2 evidence/structure checks and M3 model/adapter tests.
- `verify_m2.py`: **passed**.
- Streamlit local startup smoke: **HTTP 200** from `/_stcore/health`; process stopped cleanly. Browser visual inspection was not repeated.
- Fresh-process loader smoke: **passed**; Great Britain held-out RF picks `[44, 63, 4]`, qualifying baseline `[63, 44, 4]`, actual podium `[1, 4, 44]`.
- `git diff --check`: **passed** after final code/docs changes.

The saved model parity is also checked during the training export across all held-out feature rows. Browser-based manual testing was not repeated here; Streamlit AppTest exercised the actual callbacks and visible result components.

## Startup and demonstration

From a clean Windows checkout, install as shown in README, run the FIA preparation and RF training commands, then launch:

```powershell
python -m streamlit run app.py
```

Choose **Experimental podium replay**, select a held-out 2024 race, run the prediction, then separately open the actual-result/baseline comparison. Switch to **Enter qualifying order** to demonstrate interactive prediction. The navigation still contains M1's forecast, archive, lap estimator and Integration status. The 5-minute walkthrough is `delivery/DEMO_WALKTHROUGH.md`.

## Remaining requirements and handoff

- Point-in-time publication and roster attestations plus genuine reviewer signoff are still required before any Contract v2 production release. Do not substitute the development artifact.
- Real lap LR remains blocked by insufficient verified lap-start feature availability, clean-lap eligibility, stint/tyre-age, weather and label provenance.
- Confirm the official course rubric and any PDF/DOCX/PPTX requirement. Markdown project report, outline, walkthrough and checklist are present under `delivery/` plus the root checklist.
- Local artifacts and `.venv` are ignored and not part of the tracked handoff. A teammate must rebuild the experimental package using the README commands. First FIA download requires internet; saved-model inference is offline after rebuild.
- No changes were committed or pushed. Team review and the authorized PR/merge to `dev` remain the next Git action.
