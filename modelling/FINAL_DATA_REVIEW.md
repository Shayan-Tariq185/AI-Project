# Final data review for AI2002 F1

**Deadline:** December 6, 2026. **Branch:** `m3-modelling`. **Decision:** Production fitting remains blocked. This review corrects confirmed data defects and supplies evidence for the remaining decisions. It records no reviewer approval.

## Verified coverage

| Scope | Verified before this review | After evidence review |
| --- | --- | --- |
| Podium entries | 12 weekends, 239 driver rows per stage, 36 positives, 10 tables with numeric grid coverage | Same entries and labels. Six weekends retain complete numeric grids after correcting seven pit-lane records across six races. |
| Practice lap | 2,116 draft pairs across eight practice sessions, including 216 after the scheduled end | 216 starts at or after the observed end signal excluded from the candidate cohort. 1,900 structurally retained for further review. Zero approved. |
| Recovered issues | 84 issues and 53 qualifying events with unresolved review status | All investigated and classified in separate evidence fields. All formal review statuses remain unresolved. |

Both podium drafts use exact stage feature columns, binary labels in separate tables, and chronological UTC race metadata. Crosswalk IDs and historical availability remain pending attestation. The lap feature and label hashes, one-to-one keys, covered sessions and audit rows were checked. Existing source and uncommitted workspace work were preserved.

## Podium review and corrections

- The [FIA document index](data/handoffs_2024/audit/fia_document_index.csv) records 50 archive entries across all 12 weekends, with 49 PDF hashes and one recalled entry without a cached document. The [classification comparison](data/handoffs_2024/audit/fia_classification_comparison.csv) corroborates all 12 final top-three sets. Every populated qualifying position matched the parsed final FIA classification. Blanks remain for Zhou in Saudi Arabia and the two disqualified Haas drivers in Monaco. Removed the two Monaco gap values whose classification was invalid. [Saudi final qualifying](https://www.fia.com/sites/default/files/decision-document/2024%20Saudi%20Arabian%20Grand%20Prix%20-%20Final%20Qualifying%20Classification.pdf) · [Magnussen decision](https://www.fia.com/sites/default/files/decision-document/2024%20Monaco%20Grand%20Prix%20-%20Infringement%20-%20Car%2020%20-%20Technical%20non-compliance.pdf) · [Hulkenberg decision](https://www.fia.com/sites/default/files/decision-document/2024%20Monaco%20Grand%20Prix%20-%20Infringement%20-%20Car%2027%20-%20Technical%20non-compliance.pdf)
- Preserved the prior FIA fixes for Zhou in Austria, Pérez in Britain and Gasly in Britain (slot 19). Corrected false numeric slots for Zhou in Australia, Sargeant in China, Bottas and Zhou in Canada, and Albon in Spain. The seven pit-lane starters remain in the event roster and labels. Their numeric grid is null. The six remaining numeric-grid candidates are Bahrain, Saudi Arabia, Japan, Monaco, Belgium and Singapore. Treat those as candidates until complete roster and final revision review. [FIA final-grid index and hashes](data/handoffs_2024/audit/fia_document_index.csv)
- Recalculated draft qualifying weather for all twelve weekends using observation timestamps within the race-control interval from first qualifying start through final qualifying finish. This removes observations from outside the observed session and includes documented overruns where applicable. Observational timestamps and cached response times do not establish publication by a forecast cutoff.
- The [84-row issue review](data/handoffs_2024/audit/podium_issue_review.csv) classifies 9 narrow facts as evidenced resolved, 12 as informational, 20 as errors and 43 as unresolved. These are evidence findings, independent of M2 approval. Examples include the official Australian withdrawal, classification comparisons, invalid grid slots, provisional weather inputs and qualifying event join errors.
- The [53-row event review](data/handoffs_2024/audit/qualifying_event_review.csv) records 38 errors and 15 informational events. Official documents corroborate 48 messages. The 38 timed errors have a unique same-driver, exact-duration alternate lap row, but the original numeric lap anchor points to a different duration or an untimed record. The alternate anchors are recorded for adjudication and did not replace raw IDs in the source or retroactively resolve the best-lap feature. Five of the timed errors also lack a matching FIA car/time/duration entry.
- The [24 stage evidence rows](data/handoffs_2024/audit/stage_cutoff_evidence.csv) record observed qualifying finishes, scheduled race starts, FIA publication strings, source hashes and official document links. Verified cutoff fields remain empty. The archive's displayed CET token, archive revision, staged roster timing and per-field public availability still need corroboration. Typical remaining decisions include provisional versus final qualifying publication, grids revised for penalties, and whether a withdrawal was known before each forecast. Mixed-time practice/qualifying fields remain in the draft for review.

## Lap exclusions and policy

All eight practice sessions have one logged chequered flag and one `SESSION FINISHED` message. The [audit](data/lap/lap_candidate_audit.csv) uses the earlier observed event as a conservative start boundary, records both source row anchors in the [summary](data/lap/lap_candidate_audit.json), and keeps the calculated lap finish distinct from availability. A lap begun before the signal may finish after it. All 216 late starts also fall at or after the observed boundary and receive `exclude_from_candidate_cohort`. The retained 1,900 carry `hold_for_review`. All 2,116 remain in the original unapproved feature and label files for traceability. The audit found no directly matched practice deletion on retained draft rows. That check does not establish official clean-lap status. Original slow-lap diagnostics cover all 2,116 examples, with 1,217 above 107% and 868 above 115% of the recorded session fastest. [FIA sporting regulations, practice sessions](https://www.fia.com/sites/default/files/fia_2024_formula_1_sporting_regulations_-_issue_6_-_2024-04-30_v2.pdf)

| Decision | Supported finding | Still required |
| --- | --- | --- |
| A1 | Inclusive stint joins and completed laps before the target reproduced tyre ages and compounds. | Evidence of tyre-state availability by lap start, with off-by-one, reuse and pit-out counting confirmed. |
| A2 | Backward same-session observation joins reproduced exported dry weather; observed ages 0.062 to 59.94 seconds satisfy both the contract's proposed 120 seconds and the draft's 300 seconds. | Choose and attest one policy threshold. Verify publication latency, tie handling, and availability by the cutoff. |
| A3 | End-signal exclusions, cached flag, pit and sector checks support a narrower dry candidate set. | Approve clean-lap adjudication, slow laps, valid flying laps and time evidence. Verify target publication after lap end. Approve compounds and evaluated domain. |

## Gate decision and minimum approval queue

The [post-qualifying draft](data/handoffs_2024/post_qualifying/handoff.json), [post-grid draft](data/handoffs_2024/post_grid/handoff.json), and [historical lap draft](data/lap/handoff.json) all retain `approved_for_modeling: false`. Their current hashes, schemas and row references are useful for review. The podium stage lineage anchors a race source index, while promotion needs actual per-field record, observed, available and retrieval evidence. The lap audit has raw row anchors and the separate target remains untouched. Genuine names and review times must come from the reviewers. The existing gates rejected all three drafts, so there are **no held-out metrics or new RF/LR artifacts**.

1. **Podium cohort.** Under the unchanged numeric grid contract, collect four more full-grid completed weekends. Keep the documented pit-lane rows in the evidence. Run both stages on the same set of ten or more complete eligible weekends.
2. **Stage attestation.** For each selected weekend, resolve actual publication and revision chronology in UTC, stage-eligible rosters, dry/wet practice comparability, qualifying deletions and substitutions, and final label evidence. Tie each included field to a raw record and an availability time. Add reviewer/time only after the evidence is reviewed, then rehash both handoffs.
3. **Lap attestation.** Confirm A1/A2/A3, reconstruct lap-start availability and after-lap target publication, and approve at least five whole weekends after exclusions. Verify category and held-out circuit support before fitting.

## Reproduction and verification

The source data was read in place. The FIA cache uses `$env:TEMP/ai2002-fia-2024-index`. The OpenF1/Jolpica cache from expansion uses `$env:TEMP/ai2002-2024-rounds-11-12`. To replay from repository root with the modelling interpreter, pass these roots to the updated builders. `review_2024_fia.py --download` refreshes missing cached indexes and PDFs. Pass `--extract` with pypdf 7.2.0 installed in an isolated environment to generate the cached UTF-8 text tables. Run `--compare` after those tables exist. The comparison consumes the prior audit CSVs and corrected podium stage CSVs.

```powershell
$source = 'D:\AI_Project\m2-work\AI-Project\modelling'
$api = Join-Path $env:TEMP 'ai2002-2024-rounds-11-12'
$fia = Join-Path $env:TEMP 'ai2002-fia-2024-index'
$work = Join-Path $env:TEMP ('ai2002-review-' + [guid]::NewGuid())
python modelling/build_2024_handoffs.py --source $source --cache $api --output "$work/podium"
python modelling/build_lap_table.py --root $source --output "$work/lap"
python modelling/audit_2024_evidence.py --source $source --output "$work/podium/audit" --lap-package "$work/lap"
python modelling/review_2024_fia.py --source $source --api-cache $api --fia-cache $fia --output "$work/podium/audit" --compare
```

The full modelling suite passed 166 tests, including synthetic RF/LR, M3, adapter and M2 coverage. The final focused suite passed 13 tests after corrections. M1 passed 22 tests and 20 subtests with the installed Streamlit 1.58.0 and inherited ACLs in the Windows test process. M2 structural verification, protected source hashes and `git diff --check` passed.

## Steps to Streamlit inference after approval

- Join the approved podium features to the separate labels and manifest UTC race starts on the exact keys, preserving whole-race groups. From `modelling/` run `python m3.py reviewed_training_workflow.csv --grid-verified --post-qualifying-handoff reviewed/qualifying/handoff.json --post-grid-handoff reviewed/grid/handoff.json`. Use the existing chronological 60/20/20 protocol and report held-out results against the stage baselines.
- Load the separately approved lap features and labels, set `features.attrs.update(mode="historical", m2_handoff_path="reviewed/lap/handoff.json")`, and call `lap_model.train_lap_model(features, labels)`. Verify held-out error, baseline coverage and unsupported categories before release.
- Keep the v2 artifacts and sidecar metadata under `modelling/artifacts/v2/podium/` and `modelling/artifacts/v2/lap_time/`. Smoke-test reload and prediction parity through the [existing adapter](INTEGRATION_ADAPTER.md). Pass approved stage-specific contexts, exact driver/circuit mappings and explicit lap scenario provenance. Then connect Streamlit to the adapter, retaining stage snapshots and surfacing unsupported or unavailable inputs.

Changes in this review are limited to modelling data builders, the FIA evidence utility, review and handoff tables, focused tests, and this report. M1 application code, M3 models, contracts, and approval gates were preserved.
