# Five-minute team demo

Before presenting, run the Windows setup in [README](../README.md), build and verify the academic artifacts, start Streamlit, and open the slide deck. Leave the dashboard on Integration status. The demo uses checked-in history once the artifacts exist.

| Time | Speaker | Click order and speaking points |
|---|---|---|
| 0:00–0:40 | M1 · Interface | Slides 1–2. Show **Integration status**. Name the two prediction tasks. Explain that the existing forecast, archive and lap estimator are demos, and that Contract v2 gates require approval. |
| 0:40–1:30 | M2 · Data | Slide 3. Explain the 46 weekends, grouped chronology, official grid and named pit-lane notes, session-bounded weather, and separate labels. Explain why post-qualifying omits the grid. |
| 1:30–2:30 | M1 · Interface | Switch to browser → **Experimental podium stages** → **Post-qualifying** → **2024-dutch** → **Predict experimental podium** → **Driver scores and archived actual podium**. Explain unordered picks and retrospectively revealed labels. Switch stage to **Post-grid**, keep or reselect **2024-dutch**, point to `pit_lane` and the blank slot, then predict again. |
| 2:30–3:25 | M3 · Modelling | Slides 3 and 5. Each richer RF scored 1.80/3 vs 1.70/3 on ten races. AP/Brier changes were mixed across stages. LR used dry, clean timing, tyres and weather. State 2.72 s MAE vs 2.44 s from the training circuit mean. |
| 3:25–4:30 | M3 · Modelling | Browser → **Experimental lap regression** → circuit **Monza** → choose **SOFT** → set age to **4** and leave the default temperature → **Predict experimental lap time**. Read the seconds and mm:ss.sss outputs and explain the pooled held-out error context. Use **Lap-time estimator** briefly to show the separately labeled demo formula. |
| 4:30–5:00 | M2 · Data | Slide 7. Show that both packages rebuild from the checked-in snapshot. State that archived publication timing, release review and course submission format remain open. |

If live screen sharing fails, use slides 4 and 6, which show captured inference from the fitted artifacts. The original rank-only replay is optional and requires its separate FIA evidence setup.
