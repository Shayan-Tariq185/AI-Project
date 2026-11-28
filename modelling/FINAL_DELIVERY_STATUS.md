# AI2002 final delivery status

**Branch:** `m3-modelling`
**Status at this follow-up:** demo pages remain; a separate historical experimental replay is available; real production inference is not yet releasable.

**Follow-up milestone:** a separate historical DEVELOPMENT/EXPERIMENTAL Random Forest artifact and interactive Streamlit replay have since been added. They do not change production approval. See [EXPERIMENTAL_WORKING_APP_REPORT.md](EXPERIMENTAL_WORKING_APP_REPORT.md) for the current runnable state and actual held-out experiment results.

## Verified state and release decision

The first-release post-qualifying draft contains **12 weekends, 239 driver rows, and 36 podium-positive labels**. Its labels and classifications have source corroboration described in `FIRST_MODEL_RELEASE_REPORT.md`; this does not confer handoff approval. The packet reports **zero approved weekends**. The hashed handoff remains `review_status: unresolved`, `approved_for_modeling: false`, with no reviewer or review time. Its 12 race starts are recorded in UTC, but each `prediction_cutoffs_utc` object is empty. The following are arithmetic one-hour-before-start design cutoffs derived from those starts; they are **not** evidence that every input was historically available then, nor a reviewed roster attestation:

| Weekend | Scheduled start UTC | Proposed cutoff UTC |
| --- | --- | --- |
| Bahrain | 2024-03-02 15:00 | 2024-03-02 14:00 |
| Saudi Arabia | 2024-03-09 17:00 | 2024-03-09 16:00 |
| Australia | 2024-03-24 04:00 | 2024-03-24 03:00 |
| Japan | 2024-04-07 05:00 | 2024-04-07 04:00 |
| China | 2024-04-21 07:00 | 2024-04-21 06:00 |
| Monaco | 2024-05-26 13:00 | 2024-05-26 12:00 |
| Canada | 2024-06-09 18:00 | 2024-06-09 17:00 |
| Spain | 2024-06-23 13:00 | 2024-06-23 12:00 |
| Austria | 2024-06-30 13:00 | 2024-06-30 12:00 |
| Great Britain | 2024-07-07 14:00 | 2024-07-07 13:00 |
| Belgium | 2024-07-28 13:00 | 2024-07-28 12:00 |
| Singapore | 2024-09-22 12:00 | 2024-09-22 11:00 |

All **2,390 field-lineage rows** remain unresolved, and the packet has five unresolved issue categories: cutoff/eligible-roster attestation, weather publication, practice validity/timing, null-gap disposition, and field availability/source/reviewer signoff.

The six null practice gaps are preserved: Sargeant (Saudi Arabia), Bottas (Monaco), Gasly (Great Britain), Magnussen, Sainz and Russell (Belgium). No values were imputed. Two quarantined candidate values are documented in `field_changes.csv`. The packet's existing evidence supports candidate reconstruction but does not prove historical publication availability for every feature at a one-hour cutoff.

The existing M3 trainer was not run against production data. Its unchanged handoff gate rejects this draft because it is not explicitly approved. No production model, production metric, or approved artifact exists. The previous 7/2/3 DEVELOPMENT ONLY qualifying diagnostic (1.67 podium hits per held-out race, tied with the qualifying top-three baseline) remains the only real historical RF diagnostic reported; it is not a Contract v2 release evaluation.

The draft lap package retains **1,900 candidates**, all quarantined. A production LR release is not supported: point-in-time stint, weather and target availability plus clean-lap evidence are missing, so neither verified training rows nor a defensible temporal evaluation population is available. No real lap-model metrics or production artifacts exist.

## Integration work

Added `f1_dashboard/real_models.py`, an opt-in bridge to the existing M3 adapter. It checks artifacts separately for `post_qualifying`, `post_grid`, and lap-time inference, validates podium artifact metadata before reporting it available, and delegates predictions to the unchanged evidence-gated adapter. Missing/incompatible artifacts fail closed; there is no demo fallback in this bridge.

`app.py` now shows stage-specific real-artifact status while retaining its existing demo-only input generation and prediction path. When no real artifact is present, the UI explicitly says real inference is unavailable and that displayed demo predictions remain demo-only. The bridge can execute real inference once callers supply an approved artifact and the adapter's reviewed `PodiumContext` or `LapContext`. No evidence-backed live context provider exists in this checkout, so the Streamlit UI does not claim to run a real forecast.

The selected policy definitions remain evidence requirements rather than dataset approvals: one-hour-before-scheduled-start UTC podium cutoff; independent qualifying-stage approval; pit-lane starters retain null numeric slots and require explicit versioned semantics; lap age counts completed prior laps and retains supported reused-set age; weather is same-session, demonstrably available by lap start, no more than 120 seconds old, and conflicting ties are rejected; eligible laps are dry normal-practice SOFT/MEDIUM/HARD flying laps with valid timing/sectors and no pit/control/deletion issue. The existing lap validator already checks completed-lap age arithmetic, backward same-session weather with availability/freshness/tie checks, normal practice, clean-lap attestation, and compound scope. Current real evidence does not satisfy its approval gate. 107%/115% thresholds are review flags, not deletion criteria.

This milestone tightened the lap gate to require a source-supported dry-weather observation for historical examples and exactly the three dry compounds. `lap_handoff.a3_review_flags` reports 107% and 115% review prompts without deleting examples. The current first-release lap evidence lacks a weather `rainfall` field and publication/stint/target availability, so it cannot pass the tightened gate. The v2 post-grid numeric grid schema remains unchanged for backward compatibility; pit-lane encoding needs a separately versioned contract/model extension and is not used by the qualifying release.

## What works now

- Demo podium readiness scenarios, demo picks, demo archive, and demo lap-time estimate remain available as before.
- The M3 podium/lap APIs and integration adapter remain the only real inference path; they require compatible artifacts and approved, hash-matched evidence/context.
- Dashboard now discloses per-stage artifact absence/incompatibility. Its real-model bridge has no silent substitution behavior.
- No production training or artifact export was attempted.

## Verification

- `modelling/.venv/Scripts/python.exe -B verify_m2.py`: **passed** (recovered M2 structural checks).
- `modelling/.venv/Scripts/python.exe -B -m pytest -q test_lap_model.py`: **36 passed** after A2/A3 policy changes.
- `modelling/.venv/Scripts/python.exe -B -m pytest -q`: **156 passed** (complete M3/model/adapter/verification suite, including synthetic-only chronological training and artifact checks).
- From repository root, `modelling/.venv/Scripts/python.exe -B -m pytest -q -p no:cacheprovider tests`: **25 passed, 20 subtests passed** after artifact-status hardening.
- `git diff --check`: **passed** (Git emitted only existing LF/CRLF normalization warnings).
- Confirmed `modelling/artifacts/v2` does not exist; test artifacts stayed under ignored `.test-work/` directories.

The integration change adds `tests/test_real_models.py` for absent-stage-artifact behavior and invalid-stage rejection. Existing adapter tests continue to cover approved evidence translation, artifact absence, tamper rejection and result parity paths using synthetic-only fixtures.

## Files changed in this milestone

- `app.py` — minimal stage-specific real-artifact warning; demo paths unchanged.
- `f1_dashboard/real_models.py` — fail-closed artifact status and production-adapter bridge.
- `tests/test_real_models.py` — unavailable, incompatible and invalid-stage checks.
- `modelling/lap_handoff.py` — dry-weather/compound gate and non-deleting outlier review flags.
- `modelling/lap_synthetic.py`, `modelling/test_lap_model.py` — synthetic fixture weather and A2/A3 policy regressions.
- `modelling/FINAL_DELIVERY_STATUS.md` — this release/readiness record.

All other modified/untracked paths observed at task start were preserved; this report does not claim them as part of this milestone.

## Shortest path to real production inference

1. M2 supplies field-level historical availability/publication evidence, resolves the six practice nulls or confirms their supported missingness, attests the exact race-specific cutoff and eligible roster, and versions a complete-race post-qualifying package with matching hashes and no unresolved relevant issues.
2. An accountable reviewer records the genuine dated M2 review in that package. The qualifying handoff must explicitly set `approved_for_modeling: true`; post-grid approval is not required.
3. In the pinned modelling environment, train only after the unchanged validator passes:

   ```powershell
   cd D:\AI_Project\AI-Project\modelling
   .\.venv\Scripts\python.exe m3.py reviewed_training_workflow.csv --stage post_qualifying --post-qualifying-handoff reviewed\qualifying\handoff.json
   ```

   The workflow CSV must join separate labels and exact `race_date` values from the reviewed manifest. The trainer enforces at least ten complete chronological weekend groups, evaluates against the qualifying top-three baseline, writes the versioned artifact/metadata, and checks public-API parity.
4. Provide M1 a reviewed live `RaceInputs` plus identity-bound `PodiumContext` with matching approved handoff, start and cutoff. Call `f1_dashboard.real_models.predict_podium(...)`; preserve the returned model version and evidence. Keep grid inference disabled until its independent handoff and artifact are approved.
5. Lap release separately requires a complete reviewed lap handoff with available-at-cutoff weather/stint/target evidence, supported clean dry lap scope and approved A1/A2/A3 decisions; then use the existing LR trainer and explicit `LapContext` adapter path.

Until steps 1–4 are complete, run the app in demo mode only:

```powershell
cd D:\AI_Project\AI-Project
modelling\.venv\Scripts\python.exe -m streamlit run app.py
```

The repository-owned demo path and real M3 bridge are deliberately distinct. No real inference can be demonstrated from this checkout without the missing reviewed handoff, artifact and live context.
