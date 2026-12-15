# Power BI Dashboard Build & `.pbix` Assembly Guide

> **Note**: `.pbix` is a proprietary binary archive produced by **Microsoft Power BI Desktop**. All semantic model tables, relationships, DAX measures, Power Query M ingestion scripts, and custom theme JSON are provided in `powerbi/`—plus a live standalone HTML interactive dashboard (`dashboard/index.html`) that mirrors the exact 3-page layout using the cleaned IPL data.

## 1. Load Data into Power BI Desktop

1. Open **Power BI Desktop**.
2. Click **Get Data -> Text/CSV** (or **Oracle Database** pointing to `localhost:1521/XEPDB1` after running `sql/oracle/01_ddl_star_schema.sql` & `src/load_oracle.py`).
3. Import the 8 Star Schema tables from `data/processed/`:
   - `dim_season.csv`
   - `dim_venue.csv`
   - `dim_team.csv`
   - `dim_player.csv`
   - `dim_match.csv`
   - `fact_deliveries.csv`
   - `fact_match_batting.csv`
   - `fact_match_bowling.csv`
4. *(Optional)* Use `powerbi/m/load_star_schema.m` in **Advanced Editor** to toggle `DataSourceMode` between `"CSV"` and `"Oracle"`.

## 2. Configure Star Schema Relationships (Model View)

Ensure single-direction **1-to-many (`1 -> *`)** relationships:
- `dim_season[season_key]` -> `fact_match_batting[season_key]`, `fact_match_bowling[season_key]`, `fact_deliveries[season_key]`, `dim_match[season_key]`
- `dim_player[player_key]` -> `fact_match_batting[player_key]`, `fact_match_bowling[player_key]`, `fact_deliveries[striker_key]`
- `dim_team[team_key]` -> `fact_match_batting[batting_team_key]`, `fact_match_bowling[bowling_team_key]`
- `dim_match[match_id]` -> `fact_match_batting[match_id]`, `fact_match_bowling[match_id]`, `fact_deliveries[match_id]`
- `dim_venue[venue_key]` -> `dim_match[venue_key]`

Create one disconnected table for Page 3 (Head-to-Head Comparison):
```dax
dim_player_compare = DISTINCT ( dim_player[player_name] )
```

## 3. Apply Theme & Add DAX Measures

1. **View -> Themes -> Browse for themes** -> select `powerbi/theme/ipl_theme.json`.
2. Create a `_Measures` table and paste the measures from `powerbi/dax/measures.dax`.

## 4. Three-Page Dashboard Layout (With Slicers & Drill-Down)

### Page 1: Executive Player Cards & Career Overview
- **Slicers**: `Season Year` (`dim_season[season_year]`), `Franchise` (`dim_team[canonical_franchise]`), `Primary Role` (`dim_player[primary_role]`), `Player Search` (`dim_player[player_name]`).
- **Top KPI Cards**: Total Runs, Batting Average, Strike Rate, Wickets Taken, Bowling Economy.
- **Player Card Grid**: Player Name, Role, Span, Runs, Avg, SR, 50s/100s, Wickets, Economy.
- **Drill-Down Hierarchy**: Create hierarchy `Season -> Franchise -> Player -> Match Date` on clustered bar/line charts for Runs & Wickets.

### Page 2: Season Top Performers (Orange & Purple Cap)
- **Slicers**: `Season Year` (default latest or multi-select), `Match Phase` (`fact_deliveries[match_phase]`).
- **Visuals**:
  - Top 10 Run Scorers bar chart with `Season Batting Rank` tooltip
  - Top 10 Wicket Takers bar chart with `Season Bowling Rank` tooltip
  - Phase Strike Rate Matrix (`Powerplay`, `Middle`, `Death`)

### Page 3: Head-to-Head Player Comparison
- **Slicers**: **Player A** (`dim_player[player_name]`) vs **Player B** (`dim_player_compare[player_name]`).
- **Visuals**: Side-by-side KPI cards (Runs, Avg, SR, Boundaries, Wickets, Economy), Season-by-Season Runs Trend Line, and Match Phase Strike Rate Comparison.

5. Click **File -> Save As** -> save as `powerbi/IPL_Player_Performance.pbix`.
