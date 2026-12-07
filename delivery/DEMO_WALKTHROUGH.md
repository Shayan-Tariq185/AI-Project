# Five-minute team demo

Before presenting, build and verify the academic artifacts using the [README](../README.md), then launch Streamlit and open the nine-slide deck. The three real-model demonstrations run on the checked-in history. Only enter an upcoming packet after checking independently sourced, actual publication times.

| Time | Speaker | Click order and speaking points |
|---|---|---|
| 0:00–0:35 | M1 · Interface | Slide 1. Introduce the team, two trained-model tasks and their historical evaluation scope. |
| 0:35–1:15 | M2 · Data | Slides 2–3. Trace the source archive, official grids, observation timestamps, three data partitions and preprocessing. |
| 1:15–2:10 | M1 · Interface | Slide 5 or browser → **Podium prediction** → **Historical race** → **Post-qualifying** → **2024-dutch** → **Predict podium**. Then select **Post-grid**, retain **2024-dutch**, point to the blank slot and pit-lane flag, and predict again. Screenshots use the same race. |
| 2:10–3:10 | M3 · Modelling | Slides 4 and 6. Explain the single extra RF hit in Singapore, the two failures, mixed score metrics and the circuit-mean advantage over LR on all 983 repeat-circuit laps. Explain 119 legacy-accepted laps and 36 currently supported laps. |
| 3:10–4:10 | M3 · Modelling | Slide 7 or browser → **Lap-time prediction** → **Austin** → **HARD** → tyre age **1** and temperature **37.90 °C** → **Predict lap time**. Read 99.189 s and distinguish the two error cohorts. |
| 4:10–5:00 | M2 · Data | Slides 8–9. Open **Podium prediction → Public event ingestion → Check provider availability**. Read the source timestamps and the missing requirements. If access is unavailable, use slide 8. Open the provider section of **Forecast archive** and explain why aggregate scores include only verified prospective saves. |

Fallback uses slides 5 and 7, captured from those exact archived and lap scenarios. For a genuine upcoming event only, save an independently reviewed packet before start and compare the separately sourced official classification after publication. A synthetic scenario or retrospective replay cannot serve as that evidence.

Offline fallback for the data handoff is `python -m delivery.retrospective_replay` using the project interpreter. It shows the frozen Qatar 2024 ledger separately from the 2026 provider status. State **UNAPPROVED** for Contract v2 and name the independent signoff still needed.

## Exhibition navigation update

Use **Podium prediction → Historical race → Predict podium** and **Lap-time prediction → Predict lap time**. There are four sidebar menus. The illustrative lap formula and legacy rank-only replay have been removed from the application navigation. In **Forecast archive**, enable **Show fictional archive example** only when demonstrating the clearly labeled sample. Existing report/slide screenshots predate this navigation cleanup; record new exhibition footage from the current application.
