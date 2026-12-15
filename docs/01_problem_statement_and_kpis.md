# Problem Statement & KPI Definitions — IPL Player Performance Dashboard

## 1. Business & Analytical Problem Statement

Cricket franchises, fantasy analytics teams, sports broadcasters, and performance analysts need a single, reconciled source of truth to evaluate **Indian Premier League (IPL)** players across seasons (2008–present). Raw ball-by-ball feeds suffer from franchise name changes (e.g., *Delhi Daredevils* -> *Delhi Capitals*, *Kings XI Punjab* -> *Punjab Kings*, *Royal Challengers Bangalore* -> *Royal Challengers Bengaluru*, *Rising Pune Supergiants* vs *Rising Pune Supergiant*), inconsistent season labels (`2007/08`, `2020/21`), non-batting/non-bowling edge cases (wides, no-balls, super overs, retired hurt vs retired out, and not-out innings), and ranking ties.

This project builds an end-to-end **Python + Oracle SQL + Power BI** analytics pipeline that:
1. Cleans and standardizes raw ball-by-ball and match metadata into a **Star Schema** (`fact_deliveries`, `fact_match_player_batting`, `fact_match_player_bowling`, `dim_player`, `dim_team`, `dim_match`, `dim_season`, `dim_venue`).
2. Enforces cricket-accurate batting and bowling formulas in both **Oracle SQL** (using `RANK()`, `DENSE_RANK()`, `NULLIF`, conditional aggregation, and analytical views) and **Power BI DAX**.
3. Handles critical edge cases: **not-out innings** (denominator in batting average), **ties in rank** (`RANK` vs `DENSE_RANK` with tie-breakers), and **missing/non-legal balls data** (excluding wides from batter balls faced; excluding wides/no-balls from bowler legal balls bowled; distinguishing `0` balls faced / diamond duck).
4. Reconciles career totals (Runs, Innings, Not Outs, Batting Average, Strike Rate, Wickets, Economy) for **5 benchmark IPL players** against official IPL/ESPNcricinfo records.

---

## 2. Official KPI & Metric Definitions

### A. Batting KPIs

| KPI | Formula / Rule | Cricket Edge-Case Handling |
| :--- | :--- | :--- |
| **Innings (`inn`)** | Count of distinct matches where player appeared as `striker` or `non_striker` or was dismissed (`player_dismissed`). | Exclude Super Over deliveries (`inning <= 2`) from standard career totals unless Super Over filter is enabled. |
| **Not Outs (`no`)** | `Innings - Dismissals` where `player_dismissed = player_name` (excluding `retired hurt`). | If `dismissals = 0` and `innings > 0`, player is undefeated across all innings (`Batting Average = NULL / N/A`, never divide by zero). |
| **Total Runs (`runs`)** | $\sum \text{runs\_off\_bat}$ | Excludes all extras (`wides`, `noballs`, `byes`, `legbyes`, `penalty`). |
| **Balls Faced (`bf`)** | Count of deliveries where `striker = player` AND `wides = 0`. | No-balls **count** as balls faced by the batter; wides **do not** count as balls faced. Missing/null `wides` coerced to `0`. |
| **Batting Average (`bat_avg`)** | $\frac{\text{Total Runs}}{\text{Dismissals}}$ | Uses `NULLIF(dismissals, 0)` so players with 0 dismissals return `NULL` instead of `0` or infinity. |
| **Batting Strike Rate (`bat_sr`)** | $\frac{\text{Total Runs}}{\text{Balls Faced}} \times 100$ | Uses `NULLIF(balls_faced, 0)` to guard against missing balls data or 0-ball run-outs (`non_striker` diamond duck). |
| **Boundaries (`fours`, `sixes`)** | Count of deliveries where `runs_off_bat = 4` (or `6`) and non-boundary flag absent. | Reported both as raw counts and Boundary % = $(4\times\text{4s} + 6\times\text{6s}) / \text{Runs}$. |
| **50s & 100s** | Match innings where batter scored `50 <= match_runs < 100` (50s) or `match_runs >= 100` (100s). | Computed at `(match_id, player)` grain first, then aggregated. |
| **Dot Ball % (Batting)** | $\frac{\text{Balls with } \text{runs\_off\_bat} = 0 \text{ and } \text{wides} = 0}{\text{Balls Faced}} \times 100$ | Measures strike-rotation pressure. |

### B. Bowling KPIs

| KPI | Formula / Rule | Cricket Edge-Case Handling |
| :--- | :--- | :--- |
| **Legal Balls Bowled (`balls_bowled`)** | Count of deliveries where `bowler = player` AND `wides = 0` AND `noballs = 0`. | Wides and no-balls do **not** count toward legal overs bowled. |
| **Overs (`overs`)** | $\lfloor \text{balls\_bowled} / 6 \rfloor + (\text{balls\_bowled} \bmod 6) / 10$ | Stored as both exact decimal overs (`balls_bowled / 6.0`) for math and cricket notation (`O.B`) for display. |
| **Runs Conceded (`runs_conceded`)** | $\sum (\text{runs\_off\_bat} + \text{wides} + \text{noballs})$ | `byes`, `legbyes`, and `penalty` are **excluded** from bowler runs conceded per official cricket laws. |
| **Wickets (`wickets`)** | Count of deliveries where `wicket_type IN ('bowled', 'caught', 'caught and bowled', 'lbw', 'stumped', 'hit wicket')`. | Excludes `run out`, `retired hurt`, `retired out`, `obstructing the field`. |
| **Bowling Economy (`econ`)** | $\frac{\text{Runs Conceded}}{\text{balls\_bowled} / 6.0}$ | Uses `NULLIF(balls_bowled, 0)` to guard against missing balls data. |
| **Bowling Average (`bowl_avg`)** | $\frac{\text{Runs Conceded}}{\text{Wickets}}$ | Returns `NULL` when `wickets = 0`. |
| **Bowling Strike Rate (`bowl_sr`)** | $\frac{\text{balls\_bowled}}{\text{Wickets}}$ | Balls per wicket; returns `NULL` when `wickets = 0`. |
| **Dot Balls Bowled** | Count of legal deliveries (`wides = 0 AND noballs = 0`) where `total_runs = 0` (or `runs_off_bat + wides + noballs = 0`). | Standard T20 pressure metric; excludes boundaries and extras conceded off the bowler. |

### C. Ranking & Tie-Breaking Rules

- **Orange Cap / Top Batting Rank**: Ordered by `runs DESC, bat_sr DESC, bat_avg DESC`. Both `RANK()` (standard competition ranking: `1, 2, 2, 4`) and `DENSE_RANK()` (`1, 2, 2, 3`) are exposed in SQL views so ties in runs are transparent and deterministic.
- **Purple Cap / Top Bowling Rank**: Ordered by `wickets DESC, econ ASC, bowl_sr ASC`.
- **Qualification Thresholds**: Career rate rankings (Best Strike Rate / Best Economy) filter to minimum thresholds (e.g., `balls_faced >= 250` for career SR; `balls_bowled >= 240` / 40 overs for career Economy) to avoid 1-ball outliers skewing leaderboards.
