# M2 Data Dictionary

## Sources

- OpenF1 `/sessions`, `/drivers`, `/laps`, `/weather`, `/session_result`,
  `/starting_grid`, `/race_control`, and `/stints`.
- Jolpica results and qualifying caches are stored under
  `data/2024_<country>/raw/jolpica/` for independent cross-checking.

## Historical scope

Eight 2024 races currently have complete cached OpenF1 podium evidence:
Bahrain, Saudi Arabia, Australia, Japan, China, Monaco, Canada, and Spain.
The export has 159 training rows and is draft evidence, not M2-approved
training data.

## Core training columns

| Column | Type | Unit | Source | Missing handling |
|---|---|---:|---|---|
| race_id | string | - | Derived from OpenF1 meeting/session | Must be present |
| race_date | ISO UTC timestamp | - | OpenF1 race session | Must be present |
| race_name | string | - | Race identity | Must be present |
| circuit | string | - | OpenF1 circuit_short_name | Must be present |
| season | integer | year | Session metadata | Must be present |
| round | integer | round number | Pilot manifest | Fixed by race scope |
| driver_number | integer | car number | OpenF1 qualifying drivers | Must be unique within race |
| driver_code | string | - | Driver display name | Derived fallback |
| driver_name | string | - | OpenF1 qualifying drivers | Must be present |
| team | string | - | OpenF1 race classification | Audit if missing |
| quali_best_s | float | seconds | Qualifying laps/classification | Null if no valid result |
| quali_gap_s | float | seconds | Driver fastest minus pole | Null if no valid result |
| quali_gap_pct | float | ratio | Gap divided by reference | Null if no valid result |
| practice_best_s | float | seconds | Fastest selected practice lap | Null if no valid lap |
| practice_gap_s | float | seconds | Practice gap to fastest lap | Null if no valid lap |
| quali_air_temp_c | float | Celsius | Median qualifying weather | Null if unavailable |
| quali_track_temp_c | float | Celsius | Median qualifying weather | Null if unavailable |
| quali_humidity | float | percent | Qualifying-session median of OpenF1 `humidity` | Null if no humidity reading is cached |
| quali_rainfall | integer | 0/1 | Qualifying weather | 1 if any reading reports rain; 0 if dry readings exist; null if not measured |
| quali_wind_ms | float | m/s | Qualifying-session median of OpenF1 `wind_speed` | Null if no wind reading is cached |
| grid_position | integer | position | OpenF1 starting grid for normal qualifying | Null until verified |
| pit_lane_start | integer | 0/1 | Official starting-grid/FIA review | Null until verified; `pit_lane_start_verified=0` means unverified |
| pit_lane_start_verified | integer | 0/1 | M2 review state | 0 unresolved, 1 explicitly verified |
| quali_missing | integer | 0/1 | Derived qualifying-gap missingness | 1 if no valid qualifying time; 0 otherwise |
| practice_missing | integer | 0/1 | Derived practice-gap missingness | 1 if no valid practice lap; 0 otherwise |
| is_sprint_weekend | integer | 0/1 | Session scope review | China is 1 with Practice 1; all other normal weekends are 0 |
| wet_session | integer | 0/1 | Qualifying rainfall observations | 1 if rain > 0; 0 if dry readings exist; null if unmeasured |
| top3_finish | integer | 0/1 | Official Grand Prix race classification | 0 DNF/DNS/DSQ; null if ambiguous |

## Lap table

Lap extraction uses normal-practice `/laps`, `/stints`, `/weather`, and race
control responses. The recovered draft feature export contains 2,116 real practice laps
pending M2 review. No compound or tire-age value is invented.

## Known limitations

- The 8-race pilot is not approved training evidence.
- Deleted/reinstated laps require FIA/race-control review.
- Final grid timing and penalties require M2 verification.
- Historical forecast cutoffs are not established.
- Jolpica caches are independent cross-check evidence, not automatic approval of a field.
- Pit-lane-start status remains unverified for every exported row.
- Human M2 review remains required for grids, cutoffs, deleted laps, labels and handoff approval.
