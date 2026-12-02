# xG supplier validation, 2 December 2026

The site has reviewed xG for all 99 completed 2026/27 Bundesliga matches:
63 original Understat observations (rounds 1–7), and 36 Bundesliga Match Facts
reports (rounds 8–11). The latter are an explicitly researched alternative xG
model, not matching copies of Understat. Existing records and forecasts are
preserved. Round 12 uses only rounds 1–11.

## Decision: no new automatic supplier enabled

A fallback must reproduce existing observations, rather than merely correlate
with them. Match by season/date, home and away teams and final score, then
compare **both** xG values at their published two-decimal precision. Missing,
nonfinite or negative xG, duplicate fixtures, and mismatched scores cannot pass.

| Candidate | Understat pairs matching / compared | Bundesliga report pairs matching / compared | Decision |
| --- | ---: | ---: | --- |
| football-data.co.uk, Bundesliga 2026/27 CSV (`HxG` / `AxG`) | 0 / 63 | 0 / 36 | Rejected |
| xGTables current season, Sportmonks fixture totals | 0 / 63 | 0 / 36 | Rejected |
| Understat `getLeagueData/Bundesliga/2026`, including XHR headers | No JSON: HTTP 200 maintenance page | — | Unavailable |
| Road2Sushi Understat mirror | No current coverage to validate | — | Reports xG ending 1 November; cannot supply rounds 9–11 |
| xGTables Understat archive | Ends in 2025/26 | — | Cannot supply current season |

The maximum per-team discrepancy from saved Understat is **2.01649 xG** for
football-data and **1.75769 xG** for Sportmonks. Mean absolute differences are
0.29339 and 0.35614 respectively. These are provider/model differences, not
rounding errors. Neither feed is connected to automatic model inputs.

Sources:

- https://www.football-data.co.uk/germanym.php
- https://www.football-data.co.uk/mmz4281/2627/D1.csv
- https://www.xgtables.io/data/bundesliga/2026/
- https://www.xgtables.io/data/v1/bundesliga/2026/fixtures.csv
- https://www.xgtables.io/understat-alternative/
- https://road2sushi.com/xg-tracker/?stats_league=bundesliga
- https://understat.com/league/Bundesliga/2026
- https://understat.com/getLeagueData/Bundesliga/2026

## Reproduce the comparison

```sh
python -m spielraum.adapters.validate_xg_supplier --supplier football-data
python -m spielraum.adapters.validate_xg_supplier --supplier xgtables-sportmonks
```

Exit code 2 means the candidate does not match. This validation command never
imports xG, changes the reviewed dataset or enables a supplier, even on a match.
It stores the complete comparison in `runtime/backups/xg-validation-*.json`
and the original CSV under its SHA-256 in `runtime/cache/xg-supplier-validation/`.

## Model-fit limitation

For this update the new forecast was fitted with 100,000 iterations and 20,000
burn-in, with a second independent run. The maximum difference between the
two runs' 1X2 probabilities was 0.02709 (2.71 percentage points). This is a
repeatability check, not formal evidence of convergence. It does not repair or
replace earlier published estimates. The report is saved as
`runtime/backups/md12-repeatability-20261202.json`.
