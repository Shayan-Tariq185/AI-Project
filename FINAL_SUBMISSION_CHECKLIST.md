# Final submission checklist

**AI2002 APEX** · `integration/final-ai2002` · Due 6 December 2026

- [x] Train and evaluate richer post-qualifying and post-grid Random Forests on 46 completed historical weekends. Keep the original 12-weekend rank-only replay and build instructions.
- [x] Fit, save and reload Linear Regression on dry clean practice flying laps. Report repeated-circuit test performance and separate unseen-circuit validation coverage.
- [x] Provide saved-model inference in Streamlit for both RF stages and the lap regression. Keep M1’s demos, original replay and Contract v2 gates available in their existing paths.
- [x] Record source hashes, model input schemas, grouped splits, predictions, baselines and known limitations.
- [x] Verify source-only builds in a clean Windows checkout and fresh-process prediction parity. See the qualification in the [acceptance record](delivery/FINAL_TWO_MODEL_ACCEPTANCE.md).
- [x] Provide the [report source](delivery/PROJECT_REPORT_DRAFT.md), editable report and slide exports, browser screenshots and the [five-minute demo](delivery/DEMO_WALKTHROUGH.md).
- [x] Reproduce legacy 119/983 lap support and ship a shared joint UI/evaluation policy. The current UI accepts 36/983, with scores reported on identical accepted rows.
- [x] Run both experimental RF stages from complete manually sourced pre-race packets. Preserve synthetic mode, replay paths, forecast immutability and the Contract v2 gates.
- [x] Publish [supplemental evaluation](delivery/SUPPLEMENTAL_EVALUATION.json) with paired race evidence, ablations, lap rejection reasons and baseline residuals. Preserve [frozen results](delivery/HELD_OUT_RESULTS.json).
- [x] Regenerate the DOCX and nine-slide PPTX, including sourced figures, two stage captures, an Austin lap fallback and aligned demo cues.
- [x] Implement public provider discovery, capture hashing, cutoff-safe RF packet translation, immutable forecast evidence and official result revision reconciliation.
- [x] Provide [status evidence](delivery/FINAL_RELEASE_STATUS.md), the [gates report](delivery/CONTRACT_V2_GATES.json), [static Qatar replay](delivery/RETROSPECTIVE_QATAR_2024.json) and [provider runbook](docs/PUBLIC_EVENT_RELEASE.md).
- [x] Render and visually inspect the final Word report and slide deck. Verify Windows launch, historical replay and public availability panel.
- [x] Rebuild the academic models from the source-only copy and compare exact artifacts/predictions against the original package.
- [x] Run final adapter, reconciliation, cutoff, gate and dashboard tests. Full suite passed 247 tests and 22 subtests.
- [x] Prepare a source-only submission staging directory with an inventory and hash verification.
- [ ] Collect and independently verify the first actual prospective event packet. Save before race start and compare its later official result.
- [ ] **NEEDS USER DOCUMENT** — Confirm course upload rules, roster/IDs and data permission from the official brief, rubric and proposal. These were unavailable locally.
- [ ] Team reviews the working tree, runs the [Windows setup and demo](README.md), and submits the final course bundle under its own Git and submission process.
- [ ] Contract v2 release requires independently reviewed publication cutoffs, input/target validity, roster and identity evidence and authorized signoff.

Current status and verification are in the [final content audit](delivery/FINAL_CONTENT_AUDIT.md). The [original acceptance](delivery/FINAL_TWO_MODEL_ACCEPTANCE.md) records the earlier rebuild and delivery checkpoint.
