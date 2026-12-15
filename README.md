# Project 21 — IPL Player Performance Dashboard

End-to-end **Sports & Entertainment Analytics** project built with **Python**, **Oracle SQL (DDL, SQL*Loader, Analytical Views, PL/SQL)**, and **Power BI (DAX, Power Query M, Theme JSON, Interactive Dashboard Preview)**.

Analyzes **1,243 IPL matches** (`2007/08`–`2026`), **295,729 clean ball-by-ball deliveries**, and **808 unique players** sourced from official Cricsheet IPL CSV2 archives.

---

## Architecture & Repository Structure

```text
├── data/
│   ├── raw/                     # Downloaded Cricsheet IPL zip & CSVs (gitignored)
│   └── processed/               # Cleaned Star Schema CSVs + SQLite verification DB
├── docs/
│   ├── 01_problem_statement_and_kpis.md
│   ├── 02_star_schema_diagram.md
│   ├── 03_data_quality_report.md
│   ├── 04_insights_summary.md
│   └── 05_demo_video_script.md
├── notebooks/
│   └── 01_ipl_eda_and_cleaning.ipynb
├── powerbi/
│   ├── dax/measures.dax         # Full DAX library (Not-Out & 0-ball safe + RANKX)
│   ├── m/load_star_schema.m     # Power Query M script (CSV or Oracle DB switch)
│   ├── theme/ipl_theme.json     # Custom Midnight Gold & Teal Power BI theme
│   └── POWER_BI_BUILD_GUIDE.md  # Step-by-step .pbix assembly & drill-down guide
├── dashboard/
│   ├── index.html               # Standalone 3-page interactive dashboard preview
│   └── data/                    # Pre-exported JSON & JS bundles for dashboard
├── sql/oracle/
│   ├── 01_ddl_star_schema.sql
│   ├── 02_load_star_schema.sql
│   ├── 03_data_quality_checks.sql
│   ├── 04_analytics_views.sql
│   ├── 05_batting_bowling_ranking_queries.sql
│   └── 06_plsql_player_validation.sql
├── src/
│   ├── download_data.py         # Downloads official Cricsheet IPL CSV2 zip
│   ├── etl_clean.py             # Python cleaning, Star Schema builder & QA report
│   ├── load_oracle.py           # Direct python-oracledb loader for Star Schema
│   └── verify_and_export.py     # SQL view validation & dashboard JSON exporter
└── tests/
    └── test_ipl_pipeline.py     # Pytest suite (edge cases, ties, 5-player check)
```

---

## Quick Start

### 1. Environment Setup
```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

### 2. Download Data & Run Python ETL Pipeline
```powershell
python src\download_data.py
python src\etl_clean.py
python src\verify_and_export.py
```

### 3. Run Automated Verification Tests
```powershell
pytest -v
```

### 4. Load & Query in Oracle Database (19c / 21c / 23ai)
1. Execute `sql/oracle/01_ddl_star_schema.sql` in SQL*Plus / SQL Developer.
2. Load Star Schema CSVs into Oracle via `python-oracledb`:
   ```powershell
   python src\load_oracle.py --user <username> --password <password> --dsn localhost:1521/XEPDB1
   ```
3. Run `sql/oracle/02_load_star_schema.sql`, `03_data_quality_checks.sql`, `04_analytics_views.sql`, `05_batting_bowling_ranking_queries.sql`, and `06_plsql_player_validation.sql`.

### 5. Explore the Dashboard
- **Instant Preview**: Open `dashboard/index.html` directly in any browser (3 pages: **Player Cards & Overview**, **Season Top Performers**, **Player Comparison**).
- **Power BI Desktop (`.pbix`)**: Follow `powerbi/POWER_BI_BUILD_GUIDE.md` using `powerbi/m/load_star_schema.m`, `powerbi/dax/measures.dax`, and `powerbi/theme/ipl_theme.json`.

---

## Key Edge Cases Handled

| Test Case | Handling in Python, Oracle SQL & DAX |
| :--- | :--- |
| **Not-Out Innings** | `retired hurt` treated as not-out; `batting_average = runs / NULLIF(dismissals, 0)` returns `NULL`/`BLANK` for 57 undefeated batters. |
| **Ties in Rank** | Both `RANK()` (tie-broken by Strike Rate / Economy) and `DENSE_RANK()` exposed in Oracle SQL views (`vw_player_season_batting`, `vw_player_season_bowling`) and Power BI `RANKX`. |
| **Missing / 0-Ball Data** | Sparse `NaN` extras coerced to `0`; wides excluded from batter balls faced; `NULLIF(balls_faced, 0)` and `NULLIF(legal_balls, 0)` prevent divide-by-zero on 348 zero-ball appearances (including 55 diamond ducks). |
