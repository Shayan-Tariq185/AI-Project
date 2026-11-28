# 2024 real-data expansion and Contract v2 readiness

**Deadline requested:** December 6, 2026. **Status:** expansion and draft handoffs delivered. Production training is blocked by review and source availability evidence.

## Dataset coverage

| Dataset | Recovered baseline | Current candidate pool | Approved |
| --- | --- | --- | --- |
| Podium | 8 races, 159 driver-race rows, 24 positives | 12 races, 239 rows per stage, 36 positives. Ten weekends have complete numeric grids. | 0 races and 0 stages |
| Practice lap | 2,116 examples, 8 weekend groups | Same 2,116 feature/label pairs preserved for review. All quarantined from fitting. | 0 examples |

Verified the baseline directly against the recovered files on `m3-modelling`. The working tree already contained the earlier uncommitted M2 recovery and the untracked root entry `git`. The original eight races are Bahrain, Saudi Arabia, Australia, Japan, China, Monaco, Canada and Spain. Australia has 19 driver-race rows and the others have 20. Added Austria, Britain, Belgium and Singapore with 20 rows each. The stage pools have unique race/driver keys, exact ordered feature schemas and three positives per race stored in separate label files. UTC race starts order the manifests chronologically.

| Added GP | Qualifying / race OpenF1 keys | Post-race top three | Grid evidence |
| --- | --- | --- | --- |
| Austria | 9541 / 9550 | Russell, Piastri, Sainz | API values agree, but FIA lists Zhou in the pit lane. The draft leaves his slot null. |
| Britain | 9554 / 9558 | Hamilton, Verstappen, Norris | API values conflict for cars 10 and 11. FIA assigns Gasly slot 19 and Pérez the pit lane. The draft records slot 19 and leaves Pérez null. |
| Belgium | 9570 / 9574 | Hamilton, Piastri, Leclerc | Numeric API grids agree. The final classification reflects Russell's disqualification. |
| Singapore | 9602 / 9606 | Norris, Verstappen, Piastri | Numeric API grids agree. |

The source manifests carry the FIA grid and final classification links for the four new weekends. [Austria grid](https://www.fia.com/sites/default/files/decision-document/2024%20Austrian%20Grand%20Prix%20-%20Final%20Starting%20Grid.pdf) · [Britain grid](https://www.fia.com/sites/default/files/decision-document/2024%20British%20Grand%20Prix%20-%20Final%20Starting%20Grid.pdf) · [Belgium final classification](https://www.fia.com/sites/default/files/decision-document/2024%20Belgian%20Grand%20Prix%20-%20Final%20Race%20Classification.pdf) · [Singapore final classification](https://www.fia.com/sites/default/files/decision-document/2024%20Singapore%20Grand%20Prix%20-%20Final%20Race%20Classification.pdf)

A shell network probe initially hit the sandbox proxy and failed. Approved direct access retrieved 58 response bodies. The British query returned 404 with `Great Britain` and succeeded using `United Kingdom`. The collector bounds retries, honors numeric Retry-After up to 60 seconds, and retains response bytes and retrieval records in a temporary cache. The new and historical input digests in the draft source index were checked against cached bytes. FIA documents are URL references. Source caches were used in place and no existing cache was copied into the repository.

## Review findings

- The [issue investigation](data/handoffs_2024/audit/issue_investigation.csv) annotates all 84 recovered issues with cache findings covering entrant sets, classification, practice selection, qualifying weather, grids, scheduled times and race labels. It preserves all original review statuses.
- The [qualifying event investigation](data/handoffs_2024/audit/qualifying_event_investigation.csv) matches 53 deletion messages to cached message text and UTC timestamps. 48 match one lap by driver and lap number. Five lack a unique lap anchor. The final FIA validity decisions and any effects on best qualifying times remain open.
- FIA documents explain Australia's 19-driver field via Sargeant's withdrawal and Albon's chassis change, confirm Bearman's Saudi qualifying result and Zhou's unclassified result, and independently establish Magnussen's Monaco qualifying disqualification. The draft keeps the three historical qualifying positions with source disagreements or missing classification null. [Australia notice](https://www.fia.com/sites/default/files/decision-document/2024%20Australian%20Grand%20Prix%20-%20Information%20-%20Car%2023.pdf) · [Saudi qualifying](https://www.fia.com/sites/default/files/decision-document/2024%20Saudi%20Arabian%20Grand%20Prix%20-%20Final%20Qualifying%20Classification.pdf) · [Monaco decision](https://www.fia.com/sites/default/files/decision-document/2024%20Monaco%20Grand%20Prix%20-%20Infringement%20-%20Car%2020%20-%20Technical%20non-compliance.pdf)
- The eight source weather logs contain 161 observations outside the scheduled qualifying windows. The first eight stage exports retain their recovered values for review. The new weekends use observations within the scheduled qualifying window and valid classification segment times from Jolpica for qualifying gaps. Their practice gaps use the provisional OpenF1 pace filter. Actual session boundaries, complete qualifying pace validity, weather publication, grid revision timing and independent attestations remain pending. Historical retrieval time and scheduled times cannot establish feature availability at a forecast cutoff.
- No attestation was added. The 84 issues and 53 events still have unresolved review status. `approve_m2.py` was never run.

## Lap policies and quarantine

The [lap candidate audit](data/lap/lap_candidate_audit.csv) records per-example lap, stint and weather record anchors. The [audit summary](data/lap/lap_candidate_audit.json) records source digests for each session and exception counts. Both are included in the draft lap handoff manifest.

- **A1 remains proposed.** The matched stint's initial completed tyre laps plus elapsed laps within the inclusive stint reproduced the exported tyre ages. Source semantics support this arithmetic. Stint publication when each prediction would have run remains unproven. [OpenF1 stint definitions](https://openf1.org/docs/#stints)
- **A2 remains proposed.** The latest backward same-session weather observation reproduced the values and remained within 300 seconds, with observed ages 0.062 to 59.94 seconds. Actual publication and an approved freshness threshold are still required.
- **A3 remains proposed.** Dry SOFT/MEDIUM/HARD scope and the draft pit/sector/flag filters replayed. 216 start timestamps fall after the scheduled session end. This is evidence of a timing discrepancy requiring actual session and control records. It does not establish a rules violation. The 1,217 candidates above 107% and 868 above 115% of recorded session fastest remain flagged for clean-lap adjudication.
- The 2,116 unique IDs still have one positive target per example, and the audit matched exported drivers, circuits and raw records. All 2,116 candidates are quarantined from training because clean-lap and availability evidence remains unapproved. The 216 time exceptions are included within that quarantine. Target availability and final raw field lineage are still open.

## Handoff and training decision

The [post-qualifying](data/handoffs_2024/post_qualifying/handoff.json), [post-grid](data/handoffs_2024/post_grid/handoff.json) and [historical lap](data/lap/handoff.json) manifests are all explicitly unapproved. Their tables have exact schemas, byte hashes, separate labels, candidate identity maps and race chronology. Podium draft lineage anchors each row to its race source index. Approval still requires raw field-level evidence links, actual forecast cutoffs, per-field availability, and dated independent decisions. Austria and Britain cannot enter a full-grid training cohort under the current contract with a blank slot. Belgium and Singapore provide two full-grid candidates so the common pool can still reach ten weekends once review succeeds. The recommended ten-weekend common cohort has a provisional 6/2/2 split through Monaco, then Canada and Spain, then Belgium and Singapore. Lap data could partition into 4/2/2 only if enough complete weekend groups are approved.

The existing M3 gates rejected all three draft manifests. No real RF or LR fitting, model artifacts, held-out metrics or production adapter exercise took place. Synthetic verification does not imply model quality.

## Verification run

- Full modelling suite passed 163 tests, covering M2, M3, synthetic RF and LR fits, adapter behavior and the five-race evidence package. The final focused rerun passed 12 tests, including the three new packet, gate and quarantine checks against the 12-race data.
- M2 draft verification, cached input digest checks, and the synthetic lap evidence validator passed. These include 30 protected source checks. `git diff --check` passed.
- M1 passed 22 tests and 20 subtests with available Streamlit 1.58.0, using inherited ACLs for scratch directories in the Windows test process. No M1 app, M3 model or approval gate code was edited.

Files added in this run are `collect_2024_expansion.py`, `build_2024_handoffs.py`, `audit_2024_evidence.py`, `test_2024_handoffs.py`, the podium packets and issue audits under `data/handoffs_2024/`, the lap candidate audit tables and this report. The recovered lap draft manifest was updated to hash the new audit tables. Earlier uncommitted recovery work was preserved.

## Replay and production integration

Run from the repository root with the modelling dependencies installed. The cache used in this run is shown below. Supply a writable cache when recollecting. A lap replay starts from a copy of the generated **draft package**, or from a rebuild of that package into temporary output, so that the audit can attach its two tables and update the draft manifest.

```powershell
$source = 'D:\AI_Project\m2-work\AI-Project\modelling'
$cache = Join-Path $env:TEMP 'ai2002-2024-rounds-11-12'
$work = Join-Path $env:TEMP ('ai2002-replay-' + [guid]::NewGuid())
python modelling/collect_2024_expansion.py --cache $cache
python modelling/build_2024_handoffs.py --source $source --cache $cache --output "$work/podium"
python modelling/build_lap_table.py --root $source --output "$work/lap" --max-weather-age-seconds 300
python modelling/audit_2024_evidence.py --source $source --output "$work/audit" --lap-package "$work/lap"
python modelling/verify_m2.py
python -m pytest -q modelling
git diff --check
```

The next milestone is to resolve the evidence for the ten common podium weekends and approve at least five lap weekend groups. Once the validators accept both podium stages and a reviewed lap package, use the existing training commands in [the integration report](M2_ZIP_INTEGRATION_REPORT.md). Publish the selected v2 model, metadata and evaluation artifacts under `modelling/artifacts/v2/podium/` and `modelling/artifacts/v2/lap_time/`. Confirm saved-model parity and held-out metric reporting, then smoke-test [the adapter](INTEGRATION_ADAPTER.md) with approved inputs before wiring it into Streamlit. The adapter needs one reviewed context per stage, exact driver and circuit mappings, and explicit scenario provenance for the lap form. Preserve stage snapshots and report missing evidence or unsupported domain inputs rather than serving an unrelated forecast.
