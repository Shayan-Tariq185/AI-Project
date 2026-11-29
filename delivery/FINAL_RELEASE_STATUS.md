# APEX final release status

**Scope.** Academic experimental release on `integration/final-ai2002`, PR #8. Frozen 2023–2024 research models are preserved. Contract v2 production state is **UNAPPROVED**.

## Actual 2026 provider check

| Event | Source meeting and sessions | Normal qualifying UTC | Race start UTC | Verified availability |
|---|---|---|---|---|
| Qatar | OpenF1 meeting 1301, qualifying 11424, final practice 11423, race 11428 | 28 November 18:00–19:00 | 29 November 16:00 | The FIA Qatar index showed no final qualifying, final grid or final result at the last check on 28 November at 17:55:45 UTC. At 17:47 UTC the entry list was obtained and parsed as 22 eligible race entrants. OpenF1 session-specific roster/weather/result probes and later discovery refreshes returned 401. |
| Abu Dhabi | OpenF1 meeting 1302, qualifying 11432, final practice 11431, race 11436 | 5 December 14:00–15:00 | 6 December 13:00 | Official schedule available. The event was still in the future. FIA event index requests returned 403 and later 500. No final document could be confirmed. |

Initial OpenF1 session responses (200), Formula 1 schedules (200) and Jolpica season calendar (200) agreed on meeting dates and UTC starts. Formula 1 also served the Qatar 2024 qualifying, grid and race table endpoints. The FIA Qatar index and entry list returned 200. The entry list was published 27 November at 10:35 UTC, includes car 141, and separately identifies an FP1-only driver. Its FP3 timing PDF returned 403. No access control was bypassed. OpenF1's documented public access is historical, with authenticated live access. Local raw captures are permission-sensitive and excluded from the distribution.

Selected genuine capture hashes from the release probe:

| Capture | UTC retrieval | SHA-256 |
|---|---|---|
| Qatar F1 race hub | 28 Nov 17:37:46 | `4892bde443ca8fe4bd117c65958b315a8c43d1b25d5a9758c1b4e1f3a79dfce9` |
| Abu Dhabi F1 race hub | 28 Nov 17:38:43 | `b5493787cfccad63b4a191ffd9aff0367dd0842a71ab3e5effae1d95434fc58a` |
| OpenF1 Qatar session list | 28 Nov 17:28:22 | `04d9cdeb259e10d0981759fa2bc66ad9f9b018c526e60582d5111a2953afca17` |
| OpenF1 Abu Dhabi session list | 28 Nov 17:28:25 | `e16b0cfec37628063f9b348e2b08990d9d75a9e0972887a155f23cee9c44fc7b` |
| Jolpica season calendar | 28 Nov 17:28:23 | `acf3daec8126c8d81e4cc7270eba4c437cf83672107ea1ab93a1767ab2a3f7cb` |
| FIA Qatar entry list (Doc 11) | 28 Nov 17:47:19 | `1d4e6216e81a1a0ff79befabf269f2ecfd581aa3caa3d2b9033fe6e5bb1d5c2b` |
| First FIA Qatar decision index | 28 Nov 17:28:24 | `8a7a144f4b194828350c78b9cafffb17e456f4c28941eb4048c0a0c401369b57` |

**No genuine prospective forecast or 2026 result was saved.** Qatar normal qualifying had yet to occur and the explicit 17:39 UTC forecast attempt stopped at provider access. Abu Dhabi was pre-weekend. The scheduled times are upper boundaries for pre-start recording, never claims of source availability. [Retrospective Qatar 2024 example](RETROSPECTIVE_QATAR_2024.json).

[Formula 1 Qatar](https://www.formula1.com/en/racing/2026/qatar) · [Formula 1 Abu Dhabi](https://www.formula1.com/en/racing/2026/united-arab-emirates) · [FIA decision index](https://www.fia.com/documents/championships/fia-formula-one-world-championship-14/) · [FIA Qatar entry list](https://www.fia.com/system/files/decision-document/2026_qatar_grand_prix_-_entry_list.pdf) · [OpenF1 access](https://openf1.org/docs/) · [Jolpica calendar](https://api.jolpi.ca/ergast/f1/2026/).

## Release implementation

- `f1_dashboard/event_sources.py` captures bounded public HTTPS with local content hashes, UTC retrieval, per-provider limits, no credential requirement, and no retry on authorization failure. `event_ingestion.py` joins providers via official schedules, meeting status, session keys, circuit and roster, pairs explicitly published FIA documents with official Formula 1 tables, and bounds session observations. Unsupported practice inputs stay null.
- `event_records.py` saves the full validated packet, raw independent RF scores, unordered picks, source/model hashes, creation and save times into a write-once local evidence envelope. It retains result revisions separately and compares the earliest eligible save per event/stage to the latest verified edition. Retirement, nonclassification, non-start and disqualification stay distinct. Unresolved IDs and conflicting values stop reconciliation.
- `event_page.py` exposes public evidence and prospective results alongside the existing manual, synthetic, historical RF and practice LR routes. `event_cli.py` provides status, forecast, reconcile and performance. Offline replay never enters the prospective ledger. [Operator runbook](../docs/PUBLIC_EVENT_RELEASE.md).
- `modelling/release_gates.py` reports objective results and invokes the existing Contract v2 validators for supplied handoffs/artifacts. The [machine-readable gate report](CONTRACT_V2_GATES.json) carries the source manifest and the three academic model SHA-256 values. Contract v2 inference code and frozen evaluation are unchanged.

## Independent reviewer checklist

- **PASS** — 49 historical source files and all three academic packages pass integrity/schema checks. The frozen RF comparison remains 1.80/3 vs 1.70/3. LR full cohort remains 2.721 s vs 2.438 s and strict support remains 36/983, 1.439 s vs 1.831 s.
- **UNKNOWN** — Genuine 2026 packet. Independently verify cutoff, per-field lineage, the final FIA document and revisions, qualifying roster/driver crosswalk, official grid/pit-lane/withdrawal evidence and the contemporaneous weather capture.
- **FAIL** — Production artifact readiness. Required Contract v2 artifacts are absent from their production paths.
- **REQUIRES REVIEW** — M2 approval and the authorized release signoff, including canonical identity, lap age/staleness/validity decisions and any remaining source conflicts. Hash linkage is not an externally signed timestamp. No reviewer identity or approval was generated.

## Submission and verification

- **NEEDS USER DOCUMENT** — Official AI2002 brief, rubric and standalone original proposal were not found locally. Confirm student IDs, data redistribution permissions, required submission format and exact upload route.
- The delivery contains the editable report, nine-slide presentation, updated historical screenshots, a public-event status capture, the timed walkthrough and the Windows setup script.
- Staging destination `delivery/submission-staging/`. It is source-only, with hash inventory and reproducible model build. Raw provider captures, caches, secrets, virtual environments and generated model binaries are excluded.
- Windows CMD launch was exercised with the current project venv. `.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1 --server.headless true --browser.gatherUsageStats false` · [local dashboard](http://127.0.0.1:8501).
- The official parser matched 20 Bahrain 2024 result rows from the freshly retrieved Formula 1 table and the cached FIA final classification document 32. Podium car numbers 1, 11, 55 matched. This historical parsing check did not enter the prospective store. F1 table SHA-256 `d4844b70087ec2ed52ff748c544e8e777fa172c124c82384d73781aeedbf1214`; previously cached FIA PDF SHA-256 `e07551d61f1ba131d5336e50ada25af0a7283fcd1f20b0569244681f059d30e9`. [Official Bahrain 2024 result](https://www.formula1.com/en/results/2024/races/1229/bahrain/race-result) · [FIA Bahrain 2024 classification](https://www.fia.com/sites/default/files/decision-document/2024%20Bahrain%20Grand%20Prix%20-%20Final%20Race%20Classification.pdf).
- Microsoft Office rendered ten Word pages and nine slides. The public evidence capture and frozen scores were verified against the editable files. Health returned HTTP 200, and an Edge session exercised the public readiness check.
- Final `python -m pytest -q -p no:cacheprovider tests modelling` run passed **247 tests and 22 subtests** in 445.70 seconds. It covered the new capture/window/grid/three-digit roster, post-qualifying and post-grid RF adapters, immutable snapshots and revisions, Contract v2 gate reporting, and prospective, historical, lap, demo and archive AppTests. Focused final ingestion tests passed 8/8.
- A separate source-only copy rebuilt both forests and the lap estimator without downloading data. Every model, prediction and evaluation file hash matched the existing package. Reload parity and the M2 validator both passed.
- DOCX SHA-256 `eebc01eed739357832d58c5d1602d32d7f052a81ec334b22c6b21b5839a658bb`. PPTX SHA-256 `34467258f7538268755eddf42f84c12fd08d89dcf431b1c11dcad8caa94c135e`. Frozen results JSON SHA-256 `467d0d2f38f49387be9a534b3f81130749084a8d1e7c3a33715a7d668eb6571d`.

The [release package inventory](SUBMISSION_MANIFEST.json) records the source files and their SHA-256 hashes. The packaging script generates a fresh inventory inside each local submission tree.

## Team action

Use a permitted source for contemporary qualifying-weather evidence, verify the complete roster and final FIA publication, and save the eligible stage before its official race start. After the race, independently confirm the final classification or revision and reconcile it. Obtain the official course brief and student IDs before releasing the staging tree. Have the authorized reviewer sign off separately before considering a production release.
