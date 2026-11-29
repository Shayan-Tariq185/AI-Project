# First model release review

**Branch** `m3-modelling`
**Deadline** December 6, 2026.
**Release decision** The post-qualifying packet is ready for owner and M2 evidence review. Its production approval gate rejects it. No production artifact, release metric, or real lap model was produced.

## Post-qualifying evidence

The [Contract v2 review packet](data/first_release_2024/handoff.json) covers **12 weekends, 239 driver rows, and 36 positives**. It has exact post-qualifying features, separate targets, a candidate identity crosswalk, per-field lineage pointers, a hashed source dossier with car/session anchors, and an explicit quarantine list in its quality report. All 12 weekends are held from fitting. The earlier handoffs and the six complete numeric-grid weekends are preserved. Grid approval is independent of this release.

| Evidence | Result |
| --- | --- |
| Roster, rank and outcome | All 239 draft cars match the FIA final qualifying roster and cached OpenF1 qualifying entrants. All 12 podium sets match the FIA final race classification and cached OpenF1 results. Three qualifying positions/gaps remain null for the documented Saudi and Monaco non-classifications. Historical cutoff eligibility and identity attestations remain due. |
| Qualifying gaps | All 236 classified cars have a best FIA segment time matching OpenF1 and Jolpica. Ricciardo's Australian gap changed from 1.551 s to 2.170 s after excluding the deleted 1:17.466. |
| Practice gaps | Cached FIA practice classifications for all 12 selected sessions. The packet corroborates 233 candidate gaps with exact-millisecond same-driver OpenF1 timing rows before the observed practice-end marker, excluding pit-outs and incomplete sectors. The official classification supplies the session reference. Nineteen British values changed. Two inherited values were quarantined, leaving six unresolved practice gaps across Saudi Arabia, Monaco, Britain and Belgium. These matches support candidate values. Full practice validity and cutoff attestation remain due. |
| Weather and time | Replayed all 36 race-level weather aggregates from 761 OpenF1 observations in the 12 race-control qualifying windows. Each practice and qualifying archive's conservative publication bound precedes the diagnostic landmark one hour before scheduled race start. The bounds document evidence for the proposal. Verified production cutoff cells and per-field availability remain empty. Historical retrieval timestamps were kept as provenance where known. |

The [field changes](data/first_release_2024/field_changes.csv) list 22 changed candidate values. The [source dossier](data/first_release_2024/source_evidence.json) records official document links and digests, raw response hashes, matching practice row numbers, qualifying source matches and weather row anchors. The packet's internal references point to the dossier. Promotion still requires checked raw ancestry, reviewed cutoff/availability and dated attestations. [FIA Australia qualifying deletion decision](https://www.fia.com/sites/default/files/decision-document/2024%20Australian%20Grand%20Prix%20-%20Qualifying%20Deleted%20Lap%20Times.pdf) · [FIA British P3 classification](https://www.fia.com/sites/default/files/decision-document/2024%20British%20Grand%20Prix%20-%20P3%20Classification.pdf) · [OpenF1 documentation](https://openf1.org/docs/)

### Exact owner and M2 decision sheet

1. **Forecast landmark.** Decide whether to release a post-qualifying forecast at one hour before scheduled race start. For each of the at least ten selected weekends, resolve archive clock/revision assumptions and attest the exact UTC cutoff and eligible roster at that point. The already corroborated final qualifying roster is a candidate, with any later withdrawals or changes requiring dated treatment.
2. **Field evidence.** Attest qualifying best valid segment times and race-specific identities. Adjudicate the six practice gaps using the cars and anchors in the source dossier. Confirm dry/wet practice comparability and document any genuine missing value. Supply historic source publication evidence for each included weather aggregate or resolve its absence under the contract. A weather observation time establishes measurement timing only. Verify field-level lineage and separate result targets.
3. **Signoff.** Attach named, dated review only after the evidence meets the unchanged validator. Exclude unsupported weekends while retaining complete race groups. The production floor is ten approved whole weekends. Rehash the final selection. Independent qualifying promotion needs no grid approval.

## RF gate and historical development result

The new review packet was submitted to the existing independent training preflight in a test. The exact error was `M2 handoff is not explicitly approved for modeling`. The fit was never reached. The prior rank-only DEVELOPMENT ONLY 7/2/3 result still averages **1.67 podium hits per held-out race**, tied with qualifying top three. That is the previous diagnostic and its features differ from the full Contract v2 release workflow. No new RF comparison was run or inferred from it. [Historical development metrics](data/handoffs_2024/audit/development_qualifying_metrics.json)

## Lap eligibility and proposed decisions

The [lap quarantine register](data/first_release_2024/lap_quarantine.csv) covers the exact **1,900 retained draft IDs**. Each row has four blockers: missing stint-state availability, weather publication, target publication, and clean-lap attestation. The earlier 216 end-signal starts are excluded upstream and remain in the original audit. The raw replay checked the 1,900 same-driver/session stint, compound, age, weather and final-label joins again. All 646 weather-sidecar rows and all 27,508 draft lineage rows lack availability timestamps. There are zero approved examples. [Replay and grouped coverage](data/handoffs_2024/audit/lap_admission_diagnostics.json) · [Source-row exclusions](data/lap/lap_candidate_audit.csv)

| Policy | Evidence and impact | Owner decision |
| --- | --- | --- |
| A1 | Use completed laps before the target: initial stint age plus target lap number minus stint start. Preserve reuse: resetting initial age would change 743 rows. Australia `9483-1-10` has initial age 8 and is the second lap of the stint, giving 9. Final stint end may corroborate an archival join. | Accept this convention, including verified pit-out counting and reuse, with unknown live stint membership/state quarantined? |
| A2 | Select the latest same-session weather observation both measured and demonstrably available at lap start. Reject conflicting ties. Recommend 120 seconds maximum age. Zero of the 1,900 exceed 120 seconds by observation time, and 970 would exceed a 30-second limit. No availability evidence survives in the current package. | Accept 120 seconds and require publication or ingestion evidence at the cutoff for every selected observation? |
| A3 | Restrict the initial population to dry normal-practice flying laps on SOFT/MEDIUM/HARD. Require an eligible pre-signal start, valid timing and sectors, no pit/control exclusions, resolved deletions and a target published after finish. Use 107% and 115% flags as review prompts. Hard caps would remove 1,001 and 652 retained drafts respectively. | Accept this population and slow-lap review treatment, with ambiguous laps quarantined? |

[OpenF1 stint and weather field definitions](https://openf1.org/docs/) · [FIA sporting regulations](https://www.fia.com/sites/default/files/fia_2024_formula_1_sporting_regulations_-_issue_6_-_2024-04-30_v2.pdf)

## Regression coverage and experiment decision

A chronological split is still possible only as an audit: 4/2/2 weekends and 760/581/559 rows. Every validation and test lap is at a circuit absent from its preceding fitting pool, so the existing circuit encoding abstains on all those examples. Its same-circuit baseline also has zero supported evaluation coverage. The three retained compounds and held-out drivers are represented in the preceding fitting pools. **No historical LR fit or metrics are defensible on these inputs.**

Prefer repeated circuits across genuinely later whole-weekend periods with archived point-in-time inputs. Additional rows from a held-out weekend cannot enter its own fitting pool. A separate cross-circuit experiment could replace circuit IDs with independently available layout descriptors, fit preprocessing only on preceding events, and report coverage on unseen layouts. A circuit-relative target could subtract a circuit benchmark frozen before each prediction, derived only from earlier published laps or an independently sourced pre-event benchmark. A held-out weekend's lap mean, best lap, or full-session target statistics would leak labels. Unseen circuits without an available reference must abstain for that design. Neither alternative resolves missing tyre, weather, target and eligibility provenance in the current draft.

## Streamlit release steps

The expected production artifact directory has no approved real models. Exercise loader/hash/version and adapter paths through the existing synthetic tests. Streamlit stays on its existing demo path until reviewed live contexts and genuine artifacts are available. No application files were changed.

1. After M2 approval, join the selected qualifying features and separate labels by `race_id,driver_number` and add `race_date` from manifest UTC race starts. From `modelling/` in the pinned environment run:

   ```powershell
   python m3.py reviewed_qualifying_workflow.csv --stage post_qualifying --post-qualifying-handoff reviewed/qualifying/handoff.json
   ```

2. Publish `post_qualifying.joblib`, matching `post_qualifying.json`, and `post_qualifying_evaluation.json` in `modelling/artifacts/v2/podium/`. Compare chronological validation and held-out results with the qualifying top-three baseline. If release review needs a failure count for every held-out race, calculate it using the reloaded predictor and separate labels. Verify checksum, package IDs, dependency versions, stage and reload parity. Enable only the qualifying stage after its own live handoff and context pass.
3. In the application environment expose the repository and `modelling/` import paths. Supply a reviewed `PodiumContext` with exact identity bindings, timestamp, pace definitions and approved stage evidence to the existing adapter. Grid inference requires its own eligible input context and approved artifact. For approved lap training, load separate feature and label CSVs, set `mode="historical"` and `m2_handoff_path` in feature attrs and call `train_lap_model`. Use `LapContext` with explicit historical or hypothetical scenario provenance at inference. [Adapter interface](INTEGRATION_ADAPTER.md) · [Stage implementation and previous smoke tests](ML_DEVELOPMENT_MILESTONE.md)

## Changes and replay

Added the qualifying packet builder, lap quarantine generator, review files under `modelling/data/first_release_2024/`, integrity tests and this report. Original handoffs, ZIP source, validators, trainers and M1 files were preserved. Replay into a new output directory with the API and FIA caches from the prior milestones. If practice PDFs/text are missing, `--fetch-practice` fetches the selected FIA documents and uses pypdf layout extraction for absent text.

```powershell
$source = 'D:\AI_Project\m2-work\AI-Project\modelling'
$api = Join-Path $env:TEMP 'ai2002-2024-rounds-11-12'
$fia = Join-Path $env:TEMP 'ai2002-fia-2024-index'
$out = Join-Path $env:TEMP ('ai2002-first-release-' + [guid]::NewGuid())
python modelling/build_first_release_review.py --packets modelling/data/handoffs_2024 --source $source --api $api --fia $fia --output $out
python modelling/first_release_lap_quarantine.py --package modelling/data/lap --source $source --output "$out/lap_quarantine.csv"
```

## Verification

- Both evidence builders replayed nine release files byte for byte, including the per-ID quarantine register.
- The full modelling run passed 175 tests, including podium, lap and adapter coverage, with one failure on the first packet serialization. After the fix, the affected release test passed in the final focused run. M2 structural validation passed. The final focused run passed 15 tests, including exact schema, manifests, the real draft rejection and lap quarantine coverage. The first packet serialization wrote integral feature fields as floats. The builder now emits integer driver numbers and nullable integer qualifying ranks and rainfall.
- M1 passed 22 tests and 20 subtests in the local test environment. A direct Git comparison found no M1 or inference/approval validator modifications. The production artifact directory is absent.
- The historical protected-file baseline has 29 matching files and the previously authorized independent-trainer change in `m3.py` as its sole mismatch. The historical snapshot and check were preserved. `git diff --check` passed.
