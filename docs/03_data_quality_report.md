# Data-Quality Report — IPL Player Performance Pipeline

Generated automatically by `src/etl_clean.py` from Cricsheet IPL CSV2 raw files.

## 1. Ingestion & Completeness Summary

| Check | Raw / Observed Value | Action Taken |
| :--- | ---: | :--- |
| Raw ball-by-ball rows | 295,732 | Loaded from `all_matches.csv` |
| Clean ball-by-ball rows | 295,729 | Retained 100% valid deliveries |
| Matches parsed | 1,243 | Cross-joined with `*_info.csv` metadata |
| Duplicate delivery rows | 3 | Checked composite key `(match_id, innings, ball, striker, bowler)` |
| Negative `runs_off_bat` rows | 0 | Validated non-negative domain constraint |
| Super Over deliveries (`inning > 2`) | 175 | Flagged `is_super_over = 1`; excluded from standard career batting/bowling facts |

## 2. Standardization & Normalization

- **Season labels normalized**: `2007/08` -> `2008`, `2009/10` -> `2010`, `2020/21` -> `2020` across 19 IPL seasons (`2007/08` to `2026`).
- **Team name deduplication**: Merged typo `'Rising Pune Supergiants'` -> `'Rising Pune Supergiant'` (`raw teams: 19` -> `clean teams: 18`), and mapped historical rebrands (`Delhi Daredevils` -> `Delhi Capitals`, `Kings XI Punjab` -> `Punjab Kings`, `Royal Challengers Bangalore` -> `Royal Challengers Bengaluru`) in `dim_team.canonical_franchise`.
- **Venue consolidation**: Consolidated `60` raw venue strings down to `42` canonical venues (removing trailing city suffixes and punctuation variants like `M.Chinnaswamy Stadium`).

## 3. Sparse / Null Column Handling

Cricsheet leaves extra-type columns blank (`NaN`) when zero. All sparse numeric fields were coerced to `0` prior to SQL/Power BI load:

- `wides` nulls coerced to 0: **285,853**
- `noballs` nulls coerced to 0: **294,503**
- `byes` nulls coerced to 0: **294,984**
- `legbyes` nulls coerced to 0: **291,323**
- `penalty` nulls coerced to 0: **295,727**
- `non_boundary` nulls coerced to 0: **295,700** (identified **29** all-run 4s/6s/overthrows excluded from boundary counts)

## 4. Cricket Edge-Case Validation

- **Not-Out Innings & `retired hurt`**: Identified **4,456** not-out innings (including **19** `retired hurt` events kept as not-out and **6** `retired out` events counted as dismissals). **57** players have 0 career dismissals (`Batting Average = NULL` via `NULLIF(dismissals, 0)`).
- **Missing / Zero Balls Faced**: Found **348** batting appearances with `balls_faced = 0` (non-strikers stranded or facing only wides), including **55** diamond-duck dismissals (`balls_faced = 0, is_not_out = 0`). Strike rate uses `NULLIF(balls_faced, 0)` to prevent division-by-zero errors.
- **Zero Legal Balls Bowled**: Found **1** bowling spells with `0` legal balls (only wides/no-balls bowled). Economy and bowling strike rate guard with `NULLIF(legal_balls, 0)`.

## 5. Reconciliation Totals

- `fact_match_batting` rows: **19,111**
- `fact_match_bowling` rows: **14,700**
- `dim_player` count: **808**
- Total regular-innings batter runs (`fact_match_batting`) == Total regular-innings `runs_off_bat` (`fact_deliveries`): **381,233** (diff = **0**).
