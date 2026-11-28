# APEX · AI2002 presentation

## Two prediction problems

- Random Forest picks three drivers for an unordered race podium.
- Linear Regression estimates a clean, dry practice flying lap.
- Both are experimental historical workflows. The synthetic demos and gated Contract v2 path remain separate.

## Sources and architecture

![Historical data and inference flow](architecture.png)

## Podium experiment

- 46 completed 2023–2024 weekends. Whole-weekend split of 22 train, 14 validation and 10 test.
- Qualifying rank and gap, practice gap, and session weather. Post-grid adds a numeric slot or explicit pit-lane status.
- Each richer forest averaged 1.80/3 correct test picks, versus 1.70/3 from the matched rank-only RF and applicable grid or qualifying rules.
- Post-qualifying AP and Brier slightly worsened. Post-grid AP 0.6184 and Brier 0.08041 slightly improved. Ten test races limit the conclusion.

## Demo · podium stages

![Fitted Random Forest inference in Streamlit](screenshots/podium.png)

## Practice-lap experiment

- 4,126 retained fast laps across 40 practice weekends. 983 test laps across nine repeated circuits.
- Circuit, dry compound, reused-tyre age and latest track temperature observed before lap start.
- Held-out MAE 2.72 s, RMSE 3.52 s, R² 0.843 and signed bias +2.49 s.
- The training circuit mean scored 2.44 s MAE. The training global mean scored 7.26 s.

## Demo · practice-lap regression

![Fitted Linear Regression inference in Streamlit](screenshots/lap.png)

## Rebuild and scope

- CPU-only, source snapshot and saved-package hash checks, grouped temporal splits and fresh-process reload parity.
- Held-out scores describe archived data. Point-in-time source publication and production review remain open.
- The original rank-only replay and synthetic formula remain available in their own workspaces.
