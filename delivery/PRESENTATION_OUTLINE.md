# Presentation Outline (8–10 minutes)

1. **Motivation and scope** — F1 weekend data, podium-pick question, independent lap-time task; explain educational prototype versus production service.
2. **Sources and integrity** — FIA-linked 2024 qualifying/result evidence, separate features/labels, hash-checked public FIA PDF refresh, 12 races / 239 rows / 36 positives.
3. **Model design** — RandomForestClassifier; qualifying rank and unclassified indicator only; chronological whole-race 7/2/3 split; held-out isolation and qualifying top-three baseline.
4. **Measured results** — 1.6667 correct picks/race for both RF and qualifying baseline; AP 0.7056; Brier 0.07864; no claim of improvement.
5. **Dashboard demo** — experimental historical replay and custom qualifying order; compare predicted probabilities with actual result only after prediction; show explicit experimental warnings.
6. **Lap-time status** — show demo estimator as demo; explain why quarantined historic candidates are not used to claim LR performance.
7. **Architecture and safeguards** — separated demo / experimental / approved-production paths; no development artifact enters Contract v2 discovery.
8. **Limitations and next work** — point-in-time evidence, real lap data provenance, course-required export formats, and clean checkout/integration actions.

Do not describe the RF as approved, live, calibrated, or better than the qualifying baseline. Do not call the lap demo a trained model.
