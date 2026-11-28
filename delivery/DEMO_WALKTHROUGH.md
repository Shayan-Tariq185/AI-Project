# Five-Minute Classroom Demonstration

## Before class

1. Install Python 3.11+ dependencies as shown in README.
2. Rebuild the RF artifact from the checked-in race tables and hash-verified FIA PDFs. Public FIA access is needed the first time; the verified user cache can then be reused.
3. Launch `python -m streamlit run app.py` and open `http://localhost:8501`.
4. Confirm the navigation includes M1's forecast/archive/lap and Integration status pages plus **Experimental podium replay**.

## Live sequence

1. **0:00–0:45 — Scope:** Open the app. Point out that the forecast/archive/lap pages remain demo-only and that no production artifact is approved.
2. **0:45–1:30 — Model facts:** Open Experimental podium replay. Show the explicit warning, features (qualifying position + unclassified flag), 7/2/3 chronological race split, and held-out metrics.
3. **1:30–2:45 — Held-out prediction:** Select one of the three held-out races and run it. Show model-generated probabilities and top-three picks, then separately open the post-prediction comparison for actual podium and qualifying baseline.
4. **2:45–3:30 — Honest comparison:** Explain that held-out RF picks average 1.6667 correct per race, tied with qualifying top three, with AP 0.7056 and Brier 0.07864. This small experiment does not show superiority.
5. **3:30–4:15 — Interactive input:** Enter a small valid qualifying CSV (unique drivers/ranks, at least three classified drivers) and run an explicitly hypothetical prediction. Mention that this path cannot verify a complete real roster or cutoff.
6. **4:15–5:00 — Lap and release boundary:** Open the lap estimator and identify it as a demo, not a trained LR. Close by explaining why the draft lap set remains quarantined and what evidence is needed before production release.

If the ignored development artifact is absent on a clean checkout, follow the RF rebuild steps in README before presenting. Do not use any prediction as an official forecast.
