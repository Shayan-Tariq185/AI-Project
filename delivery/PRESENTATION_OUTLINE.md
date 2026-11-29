# APEX · AI2002 presentation

## APEX · F1 Race Prediction and Analytics

- AI2002 final project · 6 December 2026
- Two retrospective academic experiments with saved-model inference in Streamlit

## Sources and architecture

![Figure 1 · APEX team diagram based on the tracked historical snapshot and feature builders](architecture.png)

## Training and frozen splits

- 46 race weekends. Both 300-tree Random Forests fit 22 weekends in 2023, tune on 14 in early 2024 and test on 10 in late 2024.
- Qualifying rank and pace gap, practice pace and session weather. Post-grid adds grid slot and pit-lane status. Median imputation and missingness indicators are fit on training.
- LR uses 4,126 fast, dry practice laps from 40 weekends. It one-hot encodes circuit and compound, scales numeric inputs and uses a quadratic age term.
- Same-session dry track temperature comes from the latest observation at or before lap start, within 300 seconds.

## Podium results and failure cases

- Both richer forests score 18/30 picks versus 17/30 for each matched rank-only RF and applicable rank rule. The one additional hit is Singapore.
- Paired race bootstrap range for the mean gain, 0.00–0.30 hits/race. One non-tied weekend leaves weak evidence.
- Post-qualifying AP/Brier worsened slightly. Post-grid improved to 0.6184 / 0.08041. Scores are uncalibrated.
- São Paulo 0/3 and Qatar 1/3. Drop-practice and drop-weather variants each tied at 1.80 hits/race. The drop-grid variant scored 1.90 on the same post-grid roster, an exploratory result.

## Demo · both historical podium stages

![Post-qualifying replay · Dutch GP 2024 · APEX browser capture](screenshots/podium.png)
![Post-grid replay · Dutch GP 2024 · APEX browser capture](screenshots/podium_grid.png)

## Lap error and UI coverage

- All repeat-circuit test laps (983): MAE 2.721 s LR, 2.438 s circuit mean and 7.257 s global mean. LR bias +2.489 s.
- Legacy circuit-wide policy accepted 119/983. Its LR and circuit-mean MAEs were 2.075 and 2.077 s.
- Current joint policy accepts 36/983 across three circuits. MAE 1.439 s LR, 1.831 s circuit mean and 3.582 s global mean.
- Coverage depends on training support for the same circuit, compound and tyre age. Subset errors apply to those 36 laps. All 175 Lusail laps are outside UI support.

## Demo · supported practice lap

![Austin · HARD · age 1 · 37.90 °C · APEX capture using the fitted LR](screenshots/lap.png)

## Demo · public evidence readiness

![Qatar provider and schedule check · 28 November 2026 · APEX browser capture](screenshots/public_event.png)

## Prospective evidence and production status

- Formula 1, OpenF1 and Jolpica initially agreed on schedules. Qatar's FIA entry list confirms 22 race entrants. Access restrictions block incomplete stages.
- Qatar qualifying 28 Nov 18:00–19:00 UTC and race 29 Nov 16:00 UTC. Abu Dhabi qualifying 5 Dec 14:00–15:00 UTC and race 6 Dec 13:00 UTC.
- The RF can save hash-linked pre-race picks and append a later verified result edition. At the recorded check, no genuine 2026 forecast or result was eligible.
- Contract v2 stays unapproved pending an independent reviewed handoff. [FIA documents](https://www.fia.com/documents/championships/fia-formula-one-world-championship-14/) · [OpenF1](https://openf1.org/docs/) · [Formula 1 calendar](https://www.formula1.com/en/racing/2026).
