# M2 ZIP integration and training readiness

The recovered data contains **8 historical podium races, 159 driver-race rows and 24 podium positives**. The ZIP contained **1,857** draft lap examples. Replaying the source evidence after correcting the pit-in filter produced **2,116** draft lap examples across the same eight sessions. There are **zero approved podium stages and zero approved lap examples**.

## Scope and integration

The extracted project root is `D:/AI_Project/m2-work/AI-Project`. Integration used the repository at `D:/AI_Project/AI-Project` on `m3-modelling` (`8e0d381`, tracking `origin/m3-modelling`). The local remote-tracking refs were `origin/dev` at `d067d55` and `origin/m2-data-operations` at `43eef4c`, nine and seventeen commits ahead of HEAD respectively. Their merge base with HEAD was HEAD. The M2 ref added eight commits beyond dev and carried the earlier five-race export. These are local ref observations. The pre-existing untracked entry `git` was preserved.

[ZIP inventory](data/verification/zip_inventory.csv) records SHA-256, byte size and content comparison to HEAD and both remote-tracking refs for 328 files. Against the initial working tree the 195 project files comprised 53 byte-identical, 32 line-ending-only, 96 new and 14 content changes. This is distinct from comparison to Git blobs, which stores normalized text. The inventory separately lists 113 OpenF1 and 20 Jolpica raw cache files. Fifty-six OpenF1 paths already existed and matched after text normalization. The other 77 raw files stay in the extracted source. Three bytecode directories, the embedded Git directory and a large test scratch tree were excluded from file inventory. The ZIP was used as a read-only source.

| Area | Integrated files or reconciliation |
| --- | --- |
| Podium | Preserved the original five-race pilot and the existing Bahrain report. Added Monaco, Canada and Spain stage entrants, labels and reports, supplemental reports for the collection scope, the combined draft training table, Bahrain sample, schedule snapshot and eight podium result CSVs with source sidecars. The schedule includes two 2026 placeholders; their dates were outside this historical replay. |
| Lap | Rebuilt `data/lap/` features, separate labels, coverage, weather, driver/circuit crosswalks, example and lineage review worksheets, policy decisions, quarantine records and draft handoff. Omitted `lap_table.csv` because the ZIP file was byte-identical to `lap_features.csv`. Omitted aggregate `labels.csv` and `post_grid_features.csv` aliases for the combined historical table. The per-race forecast tables and separate labels remain available. |
| Verification | Added expanded issues, qualifying events and scope, source cross-check outputs and the ZIP inventory. Ported the five-race verification hash portability work from `84d1057`. The protected-file validator resolves paths within this checkout. Its baseline hashes are derived from immutable `8e0d381` M3 blobs and the three selected `84d1057` verification blobs, with the commit recorded per entry. The historical baseline remains in Git history. |
| Scripts and docs | Recovered M2 collection, Jolpica, table/export builders, source cross-check, read-only podium check, issue expansion, upcoming-input drafts, verifier and tests. Added the M2 guide and data dictionary, verification log and report section. Preserved the branch modelling README, contracts, model code and integration adapter. Left M1 UI, application and dashboard bridge differences from the ZIP/dev out of scope. |
| Approval | Audited and excluded `approve_m2.py`. It hard-codes a reviewer and sets verification fields, timestamps and policy statuses across unresolved records without independent approval evidence. It also sets pit-lane verification in bulk. It was never executed. |

## Podium audit

The chronological coverage is Bahrain, Saudi Arabia, Australia, Japan, China, Monaco, Canada and Spain. Australia has 19 drivers and the other races have 20. The combined table replay reproduced 159 rows exactly at the parsed-table level. Race and driver keys are unique and labels are binary. Each race has three positives corresponding to the three positions in its podium CSV. Each collected race has a full set of distinct grid slots for its field. All 159 pit-lane values are null and all verification flags are zero.

Cached OpenF1 and Jolpica results, grids, qualifying entrant sets and race dates were compared for eight complete races with zero mismatches in the compared fields. The podium source records still require official penalty and disqualification review. Source retrieval and file modification metadata cannot establish official publication at a forecast cutoff.

The combined draft has one missing qualifying gap and one missing practice gap, with the corresponding qualifying percentage also missing. The post-qualifying stage has two null positions and one missing practice gap in Monaco, and one null position and one missing qualifying gap in Saudi Arabia. Gaps are nonnegative. Post-qualifying tables omit grid and targets, and the post-grid tables add grid with targets supplied separately. The combined file joins outcomes for inspection and uses alternate field names. It needs a reviewed stage-specific schema and explicit projections before it could become an M3 training workflow. Qualifying and practice best-time reconstruction, weather and classification publication, entrant decisions, final-grid release, pit-lane treatment and point-in-time availability still require review. There is no evidence sufficient to clear time leakage.

Miami and Emilia-Romagna have failure reports recording HTTP 404 for the archived session queries. The only ten rows in the schedule are the eight historical races plus two upcoming placeholders. M3 requires ten **reviewed historical races** and two approved stage handoffs. The current shortfall is two collected weekends and all ten approvals.

## Lap audit

The stale documentation claimed 1,932 examples. The ZIP feature and label files each contain 1,857 rows. Its policy JSON had a manifest digest mismatch because the builder wrote another policy document after hashing. The rebuilt generator uses one policy write before hashing, explicit LF for hashed CSV/JSON output and an explicit export destination. The recovered draft handoff includes exact byte hashes, columns and row counts. Draft lineage describes the derived export and leaves availability blank. Missing rainfall is quarantined instead of being treated as dry, and the 300-second observation-age bound is applied by default.

| Session | Draft candidates |
| --- | ---: |
| Bahrain P3 | 171 |
| Saudi Arabia P3 | 183 |
| Australia P3 | 243 |
| Japan P3 | 290 |
| China P1 | 335 |
| Monaco P3 | 301 |
| Canada P3 | 387 |
| Spain P3 | 206 |
| Total | 2,116 |

The 3,321 practice lap records reconcile to 2,116 accepted candidates and 1,205 exclusions. The exclusions are 159 opening laps, 487 pit-outs, 395 inferred pit-ins, 96 flagged laps and 68 invalid targets. The pit-in filter now looks for a following pit-out by the same driver. Three flag windows were unclosed, and no additional candidate overlapped those windows after the earlier filters. The slow-lap marks overlap and are excluded from that accounting. There are 1,217 examples above 107% of session fastest and 868 above 115%. They remain for human review, so candidate counts overstate established clean laps.

All examples have unique IDs and one corresponding separate positive-duration label. Raw replay checked each exported lap timestamp, duration, sectors, stint membership, compound, age calculation and latest observed dry weather in the same session. Compounds total 1,364 SOFT, 573 MEDIUM and 179 HARD, with tyre ages 1?23 laps and temperatures 24.7?48.5 ?C. Observation age is 0.062?59.94 seconds. A1 proposes inclusive stint intervals and completed laps before the target. A2 proposes backward weather matching within 300 seconds using observation timestamps as a provisional proxy for publication. A3 proposes dry normal-practice flying laps, flags and pit filtering, plus human review of slow laps and deletions. All three decisions are proposed. Stint and weather publication, target availability, verified identities, raw field lineage and clean-lap attestations are still required. The placeholders in the example and lineage sidecars do not satisfy those requirements.

The eight candidate weekends could be grouped 4/2/2 chronologically (Bahrain through Japan, China and Monaco, Canada and Spain). M3 requires at least five **approved** weekend groups before a lap split, and its loader rejected this draft. Review could reduce coverage, especially for circuit/category support in the later partitions.

## Approval and evidence

The original register has 57 unresolved issues and 12 unresolved qualifying events. The expanded register has 84 unresolved issues and 53 unresolved events, all with empty review identities and timestamps. The expanded totals include the originals. The lap handoff quarantines unresolved evidence and has `approved_for_modeling: false`. No formal podium handoff, verified prediction cutoff, approved final grid or official penalty attestation was recovered. Raw source references absent from the repository can be checked against the path and hash inventory using the extracted workspace. The protected M3 contracts and runtime gates were preserved.

## Executed checks

| Check | Result |
| --- | --- |
| Full M3 and existing verification suite | 154 passed, including adapter, podium, lap, pilot and verification tests. Tests used synthetic models and the suite's ignored scratch directories. |
| Focused M2 suite | 9 passed, including quarantine for missing stints and the pit-in, cutoff and missing-rainfall regression. |
| Five-race verification via stdlib | 7 passed, including source hashes, evidence row references and generated worksheet snapshots. |
| Synthetic lap handoff evidence validator | Passed schemas, links, unapproved template and hashes for 30 protected files. |
| Offline draft replay and verifier | Built 159 podium rows and 2,116 lap examples in temporary output. Both the recovered repository draft and the replay passed structural verification. M3 rejected the unapproved lap handoff. |
| Cross-source and podium checks | Eight races compared and zero mismatches reported. All eight podiums still require official penalty review. |
| M1 suite | 22 passed and 20 subtests passed with inherited ACLs for per-test scratch directories. The standard Windows invocation had 19 passes and three archive-test failures because Python's private temporary folder ACL denied access in this sandbox. The rerun adjusted directory creation only in the test process. |
| Git whitespace and scope | `git diff --check` passed. New Python files parsed and new Python and Markdown files had no trailing whitespace. The only path outside modelling in status is the pre-existing `git` entry. |

The pinned modelling packages were available in an existing local environment. The M1 run used the available Streamlit 1.58.0 rather than the repository pin of 1.67.0. An isolated dependency install could not reach PyPI from the sandbox.

## Reproduction and next milestone

Run draft replay with the extracted source as input and a separate writable output directory. From the repository root:

```powershell
$source = 'D:\AI_Project\m2-work\AI-Project\modelling'
$work = Join-Path $env:TEMP ('m2-replay-' + [guid]::NewGuid())
python modelling/build_m2_deliverables.py --root $source --output "$work/data"
python modelling/crosscheck_sources.py --root $source --output "$work/crosscheck"
python modelling/confirm_podium.py --root $source
python modelling/verify_m2.py --root $work
```

The next milestone is a reviewed Contract v2 handoff for both podium stages and a separately reviewed lap package. Recover the two missing race weekends or collect two alternatives with complete evidence. Resolve the register with genuine dated decisions and build stage-specific cutoffs, approved labels, identity mappings and raw field lineage. Confirm lap policy A1?A3, review clean candidates and target availability, then recheck split and category coverage before fitting.

Once those gates pass, from `modelling/` use the reviewed podium workflow and both manifests:

```text
python m3.py reviewed_training_workflow.csv --grid-verified --post-qualifying-handoff reviewed/qualifying/handoff.json --post-grid-handoff reviewed/grid/handoff.json
```

For approved lap evidence:

```python
import pandas as pd
from lap_model import train_lap_model

features = pd.read_csv("reviewed/lap/lap_features.csv")
labels = pd.read_csv("reviewed/lap/lap_labels.csv")
features.attrs.update(mode="historical", m2_handoff_path="reviewed/lap/handoff.json")
evaluation = train_lap_model(features, labels)
```

M3 writes v2 artifacts and evaluation reports under `artifacts/v2/podium/` and `artifacts/v2/lap_time/`. The existing adapter translates to M1 `PodiumResult` and `LapEstimate` using approved evidence and exact identity, timing and feature mappings. Validate saved-model inference through that adapter before wiring real forecasts into the UI. No production model was trained and no production artifact was generated in this run.
