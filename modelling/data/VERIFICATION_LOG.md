# M2 Verification Log

## Scope

The implementation verified cached 2024 evidence across the successfully
collected races. Miami and Emilia-Romagna remain excluded because OpenF1
sessions or complete race evidence were unavailable.

| Race | Race/driver coverage | Podium label count | Grid structure | M2 approval |
|---|---:|---:|---|---|
| 2024_australia_gp | 19 | 3 | True | unresolved |
| 2024_bahrain_gp | 20 | 3 | True | unresolved |
| 2024_canada_gp | 20 | 3 | True | unresolved |
| 2024_china_gp | 20 | 3 | True | unresolved |
| 2024_emilia_romagna_gp | 0 | 0 | False | unresolved |
| 2024_japan_gp | 20 | 3 | True | unresolved |
| 2024_miami_gp | 0 | 0 | False | unresolved |
| 2024_monaco_gp | 20 | 3 | True | unresolved |
| 2024_saudi_arabia_gp | 20 | 3 | True | unresolved |
| 2024_spain_gp | 20 | 3 | True | unresolved |

## Verification items

- Raw cache coverage: 8 collected 2024 races are complete; Miami and Emilia-Romagna are excluded.
- Driver uniqueness: passed in the combined podium feature tables.
- Exactly three podium positives: check per race before approval.
- Negative or zero qualifying gaps: reject negative values.
- Negative or zero lap durations: keep invalid rows excluded.
- Duplicate race/driver keys: reject.
- Weather timestamps: must fall inside the qualifying/practice session in a reviewed export.
- Leakage: race outcomes and race telemetry are kept out of forecast feature tables.
- Final grid: unresolved.
- Forecast cutoffs: unresolved.
- Lap features: 2,116 real practice laps are exported; M2 lap handoff approval remains unresolved.
- Jolpica verification: cached results and qualifying cross-check ran for 8 races with 0 mismatches.

## Evidence locations

- `modelling/data/pilot_2024/`
- `modelling/data/2024_<country>/raw/`
- `modelling/verification/issues.csv`
- `modelling/verification/CHECKLIST.md`
