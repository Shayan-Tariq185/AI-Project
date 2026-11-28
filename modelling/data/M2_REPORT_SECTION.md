# M2 Report Section

## Data sources

M2 used cached OpenF1 `/sessions`, `/drivers`, `/laps`, `/weather`,
`/session_result`, `/starting_grid`, `/race_control`, and `/stints` responses.
Jolpica results and qualifying caches are used for cross-checking race date,
driver set, qualifying, grid, and podium evidence.

## Feature preparation

The pilot creates separate post-qualifying and post-grid feature tables. Qualifying
pace uses the valid fastest lap in normal qualifying, practice pace uses the latest
comparable practice lap set, and weather uses qualifying-session median values.
Race classifications are converted to a separate binary podium label table.

## Lap handling

The practice lap handoff uses clean normal-practice laps, exact stint interval
matching, tire-age derivation, and backward weather matching. Current exports
contain 2,116 real rows; all remain draft until clean-lap, deletion, stint,
crosswalk, and target-availability review is complete.

## Missing and unusual values

Missing values remain null. They are not median-imputed or replaced with guessing
in exported M2 data. DNF/DNS/DSQ labels follow the contract where classification
is unambiguous. Deleted laps and unknown official validity remain unresolved.

## Limitations

The 8-race pilot is a data implementation and smoke test. It is not enough for
production training until M2 review is complete. Miami and Emilia-Romagna
remain excluded because the archived collection requests returned HTTP 404. Final grids,
forecast publication cutoffs, lap validity, full M2 handoffs, and official
post-penalty podium confirmation remain unresolved.
