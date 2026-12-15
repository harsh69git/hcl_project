"""Local SQL Verification & Dashboard JSON Exporter.

Mirrors the Oracle SQL views and ranking queries in SQLite to validate:
1. Not-out innings & undefeated career NULLIF protection
2. Ties in rank (RANK vs DENSE_RANK)
3. Missing / zero-balls data NULLIF protection
4. 5-player benchmark statistics (V Kohli, RG Sharma, MS Dhoni, DA Warner, JJ Bumrah)
5. Season Orange Cap / Purple Cap leaders & phase splits
6. Exports clean JSON payload for the interactive HTML dashboard preview.
"""

from __future__ import annotations

import argparse
import json
import sqlite3
from pathlib import Path
from typing import Any
import pandas as pd


TABLES = [
    "dim_season",
    "dim_venue",
    "dim_team",
    "dim_player",
    "dim_match",
    "fact_deliveries",
    "fact_match_batting",
    "fact_match_bowling",
]

SQLITE_VIEWS_SQL = """
DROP VIEW IF EXISTS vw_player_cards;
DROP VIEW IF EXISTS vw_player_phase_splits;
DROP VIEW IF EXISTS vw_player_season_bowling;
DROP VIEW IF EXISTS vw_player_season_batting;
DROP VIEW IF EXISTS vw_player_bowling_career;
DROP VIEW IF EXISTS vw_player_batting_career;

CREATE VIEW vw_player_batting_career AS
SELECT
    p.player_key,
    p.player_name,
    p.primary_role,
    p.debut_season,
    p.last_season,
    COUNT(DISTINCT f.match_id) AS matches_batted,
    COUNT(*) AS innings,
    SUM(f.is_not_out) AS not_outs,
    SUM(CASE WHEN f.is_not_out = 0 THEN 1 ELSE 0 END) AS dismissals,
    SUM(f.runs_scored) AS runs,
    SUM(f.balls_faced) AS balls_faced,
    MAX(f.runs_scored) AS highest_score,
    SUM(f.fours) AS fours,
    SUM(f.sixes) AS sixes,
    SUM(f.dot_balls) AS dot_balls,
    SUM(f.is_fifty) AS fifties,
    SUM(f.is_hundred) AS hundreds,
    ROUND(
        CAST(SUM(f.runs_scored) AS REAL) / NULLIF(SUM(CASE WHEN f.is_not_out = 0 THEN 1 ELSE 0 END), 0),
        2
    ) AS batting_average,
    ROUND(
        (CAST(SUM(f.runs_scored) AS REAL) * 100.0) / NULLIF(SUM(f.balls_faced), 0),
        2
    ) AS strike_rate,
    ROUND(
        (CAST(SUM(f.fours) * 4 + SUM(f.sixes) * 6 AS REAL) * 100.0) / NULLIF(SUM(f.runs_scored), 0),
        2
    ) AS boundary_pct
FROM fact_match_batting f
JOIN dim_player p ON f.player_key = p.player_key
GROUP BY p.player_key, p.player_name, p.primary_role, p.debut_season, p.last_season;

CREATE VIEW vw_player_bowling_career AS
SELECT
    p.player_key,
    p.player_name,
    p.primary_role,
    COUNT(DISTINCT f.match_id) AS matches_bowled,
    COUNT(*) AS innings_bowled,
    SUM(f.legal_balls) AS legal_balls,
    CAST(SUM(f.legal_balls) / 6 AS TEXT) || '.' || CAST(SUM(f.legal_balls) % 6 AS TEXT) AS overs_display,
    ROUND(CAST(SUM(f.legal_balls) AS REAL) / 6.0, 2) AS overs_decimal,
    SUM(f.runs_conceded) AS runs_conceded,
    SUM(f.wickets_taken) AS wickets,
    SUM(f.dot_balls_bowled) AS dot_balls_bowled,
    SUM(f.wides_conceded) AS wides,
    SUM(f.noballs_conceded) AS noballs,
    SUM(f.is_four_wickets) AS four_wickets,
    SUM(f.is_five_wickets) AS five_wickets,
    ROUND(
        CAST(SUM(f.runs_conceded) AS REAL) / NULLIF(CAST(SUM(f.legal_balls) AS REAL) / 6.0, 0),
        2
    ) AS economy_rate,
    ROUND(
        CAST(SUM(f.runs_conceded) AS REAL) / NULLIF(SUM(f.wickets_taken), 0),
        2
    ) AS bowling_average,
    ROUND(
        CAST(SUM(f.legal_balls) AS REAL) / NULLIF(SUM(f.wickets_taken), 0),
        2
    ) AS bowling_strike_rate,
    ROUND(
        (CAST(SUM(f.dot_balls_bowled) AS REAL) * 100.0) / NULLIF(SUM(f.legal_balls), 0),
        2
    ) AS dot_ball_pct
FROM fact_match_bowling f
JOIN dim_player p ON f.player_key = p.player_key
GROUP BY p.player_key, p.player_name, p.primary_role;

CREATE VIEW vw_player_season_batting AS
WITH season_agg AS (
    SELECT
        s.season_key,
        s.season_year,
        s.season_label,
        p.player_key,
        p.player_name,
        MAX(t.canonical_franchise) AS primary_franchise,
        COUNT(*) AS innings,
        SUM(f.is_not_out) AS not_outs,
        SUM(CASE WHEN f.is_not_out = 0 THEN 1 ELSE 0 END) AS dismissals,
        SUM(f.runs_scored) AS runs,
        SUM(f.balls_faced) AS balls_faced,
        MAX(f.runs_scored) AS highest_score,
        SUM(f.fours) AS fours,
        SUM(f.sixes) AS sixes,
        SUM(f.is_fifty) AS fifties,
        SUM(f.is_hundred) AS hundreds,
        ROUND(CAST(SUM(f.runs_scored) AS REAL) / NULLIF(SUM(CASE WHEN f.is_not_out = 0 THEN 1 ELSE 0 END), 0), 2) AS batting_average,
        ROUND((CAST(SUM(f.runs_scored) AS REAL) * 100.0) / NULLIF(SUM(f.balls_faced), 0), 2) AS strike_rate
    FROM fact_match_batting f
    JOIN dim_season s ON f.season_key = s.season_key
    JOIN dim_player p ON f.player_key = p.player_key
    JOIN dim_team t   ON f.batting_team_key = t.team_key
    GROUP BY s.season_key, s.season_year, s.season_label, p.player_key, p.player_name
)
SELECT
    sa.*,
    RANK() OVER (
        PARTITION BY sa.season_year
        ORDER BY sa.runs DESC, COALESCE(sa.strike_rate, 0) DESC
    ) AS season_run_rank,
    DENSE_RANK() OVER (
        PARTITION BY sa.season_year
        ORDER BY sa.runs DESC
    ) AS season_run_dense_rank
FROM season_agg sa;

CREATE VIEW vw_player_season_bowling AS
WITH season_agg AS (
    SELECT
        s.season_key,
        s.season_year,
        s.season_label,
        p.player_key,
        p.player_name,
        MAX(t.canonical_franchise) AS primary_franchise,
        COUNT(*) AS innings_bowled,
        SUM(f.legal_balls) AS legal_balls,
        ROUND(CAST(SUM(f.legal_balls) AS REAL) / 6.0, 2) AS overs_decimal,
        SUM(f.runs_conceded) AS runs_conceded,
        SUM(f.wickets_taken) AS wickets,
        SUM(f.dot_balls_bowled) AS dot_balls_bowled,
        ROUND(CAST(SUM(f.runs_conceded) AS REAL) / NULLIF(CAST(SUM(f.legal_balls) AS REAL) / 6.0, 0), 2) AS economy_rate,
        ROUND(CAST(SUM(f.runs_conceded) AS REAL) / NULLIF(SUM(f.wickets_taken), 0), 2) AS bowling_average,
        ROUND(CAST(SUM(f.legal_balls) AS REAL) / NULLIF(SUM(f.wickets_taken), 0), 2) AS bowling_strike_rate
    FROM fact_match_bowling f
    JOIN dim_season s ON f.season_key = s.season_key
    JOIN dim_player p ON f.player_key = p.player_key
    JOIN dim_team t   ON f.bowling_team_key = t.team_key
    GROUP BY s.season_key, s.season_year, s.season_label, p.player_key, p.player_name
)
SELECT
    sa.*,
    RANK() OVER (
        PARTITION BY sa.season_year
        ORDER BY sa.wickets DESC, COALESCE(sa.economy_rate, 999) ASC
    ) AS season_wicket_rank,
    DENSE_RANK() OVER (
        PARTITION BY sa.season_year
        ORDER BY sa.wickets DESC
    ) AS season_wicket_dense_rank
FROM season_agg sa;

CREATE VIEW vw_player_phase_splits AS
SELECT
    p.player_key,
    p.player_name,
    d.match_phase,
    COUNT(CASE WHEN d.is_batter_ball = 1 THEN 1 END) AS balls_faced,
    SUM(d.runs_off_bat) AS runs_scored,
    SUM(CASE WHEN d.runs_off_bat = 4 THEN 1 ELSE 0 END) AS fours,
    SUM(CASE WHEN d.runs_off_bat = 6 THEN 1 ELSE 0 END) AS sixes,
    ROUND((CAST(SUM(d.runs_off_bat) AS REAL) * 100.0) / NULLIF(COUNT(CASE WHEN d.is_batter_ball = 1 THEN 1 END), 0), 2) AS strike_rate
FROM fact_deliveries d
JOIN dim_player p ON d.striker_key = p.player_key
WHERE d.is_super_over = 0
GROUP BY p.player_key, p.player_name, d.match_phase;

CREATE VIEW vw_player_cards AS
SELECT
    p.player_key,
    p.player_name,
    p.primary_role,
    p.debut_season,
    p.last_season,
    COALESCE(bat.innings, 0)         AS bat_innings,
    COALESCE(bat.not_outs, 0)        AS bat_not_outs,
    COALESCE(bat.runs, 0)            AS bat_runs,
    COALESCE(bat.balls_faced, 0)     AS bat_balls_faced,
    COALESCE(bat.highest_score, 0)   AS bat_highest_score,
    bat.batting_average              AS bat_average,
    bat.strike_rate                  AS bat_strike_rate,
    COALESCE(bat.fours, 0)           AS bat_fours,
    COALESCE(bat.sixes, 0)           AS bat_sixes,
    COALESCE(bat.fifties, 0)         AS bat_fifties,
    COALESCE(bat.hundreds, 0)        AS bat_hundreds,
    COALESCE(bowl.innings_bowled, 0) AS bowl_innings,
    COALESCE(bowl.legal_balls, 0)    AS bowl_legal_balls,
    bowl.overs_display               AS bowl_overs,
    COALESCE(bowl.runs_conceded, 0)  AS bowl_runs_conceded,
    COALESCE(bowl.wickets, 0)        AS bowl_wickets,
    bowl.economy_rate                AS bowl_economy,
    bowl.bowling_average             AS bowl_average,
    bowl.bowling_strike_rate         AS bowl_strike_rate,
    COALESCE(bowl.four_wickets, 0)   AS bowl_4w,
    COALESCE(bowl.five_wickets, 0)   AS bowl_5w
FROM dim_player p
LEFT JOIN vw_player_batting_career bat  ON p.player_key = bat.player_key
LEFT JOIN vw_player_bowling_career bowl ON p.player_key = bowl.player_key;
"""


def build_sqlite_db(data_dir: Path) -> Path:
    """Populate SQLite DB from Star Schema CSVs and build analytical views."""
    db_path = data_dir / "ipl_analytics.db"
    if db_path.exists():
        db_path.unlink()

    with sqlite3.connect(db_path) as conn:
        for table in TABLES:
            df = pd.read_csv(data_dir / f"{table}.csv", low_memory=False)
            df.to_sql(table, conn, if_exists="replace", index=False)
        conn.executescript(SQLITE_VIEWS_SQL)
        conn.commit()
    return db_path


def query_records(conn: sqlite3.Connection, sql: str) -> list[dict[str, Any]]:
    cur = conn.execute(sql)
    cols = [d[0] for d in cur.description]
    return [dict(zip(cols, row)) for row in cur.fetchall()]


def export_dashboard_json(db_path: Path, out_json: Path) -> dict[str, Any]:
    """Export pre-computed analytics from SQL views for the interactive HTML dashboard."""
    out_json.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as conn:
        kpis = query_records(
            conn,
            """
            SELECT
                (SELECT COUNT(*) FROM dim_match) AS total_matches,
                (SELECT COUNT(*) FROM dim_player) AS total_players,
                (SELECT COUNT(*) FROM dim_season) AS total_seasons,
                (SELECT SUM(runs_scored) FROM fact_match_batting) AS total_runs,
                (SELECT SUM(wickets_taken) FROM fact_match_bowling) AS total_wickets,
                (SELECT SUM(fours) FROM fact_match_batting) AS total_fours,
                (SELECT SUM(sixes) FROM fact_match_batting) AS total_sixes
            """,
        )[0]

        player_cards = query_records(
            conn,
            """
            SELECT
                c.*,
                (
                    SELECT t.canonical_franchise
                    FROM fact_match_batting fb
                    JOIN dim_team t ON fb.batting_team_key = t.team_key
                    WHERE fb.player_key = c.player_key
                    GROUP BY t.canonical_franchise
                    ORDER BY COUNT(*) DESC
                    LIMIT 1
                ) AS latest_bat_franchise,
                (
                    SELECT t.canonical_franchise
                    FROM fact_match_bowling fw
                    JOIN dim_team t ON fw.bowling_team_key = t.team_key
                    WHERE fw.player_key = c.player_key
                    GROUP BY t.canonical_franchise
                    ORDER BY COUNT(*) DESC
                    LIMIT 1
                ) AS latest_bowl_franchise
            FROM vw_player_cards c
            ORDER BY c.bat_runs DESC, c.bowl_wickets DESC
            """,
        )

        season_batting = query_records(
            conn,
            """
            SELECT * FROM vw_player_season_batting
            WHERE season_run_dense_rank <= 15
            ORDER BY season_year DESC, season_run_rank ASC
            """,
        )

        season_bowling = query_records(
            conn,
            """
            SELECT * FROM vw_player_season_bowling
            WHERE season_wicket_dense_rank <= 15
            ORDER BY season_year DESC, season_wicket_rank ASC
            """,
        )

        # Full season history for top 100 players by runs or wickets for Player Comparison & Trend Charts
        player_season_bat_all = query_records(
            conn,
            """
            SELECT sb.season_year, sb.player_name, sb.primary_franchise, sb.innings, sb.runs,
                   sb.batting_average, sb.strike_rate, sb.fours, sb.sixes
            FROM vw_player_season_batting sb
            WHERE sb.player_key IN (
                SELECT player_key FROM vw_player_cards
                WHERE bat_runs >= 300 OR bowl_wickets >= 25
            )
            ORDER BY sb.player_name, sb.season_year
            """,
        )

        player_season_bowl_all = query_records(
            conn,
            """
            SELECT sw.season_year, sw.player_name, sw.primary_franchise, sw.innings_bowled,
                   sw.overs_decimal, sw.wickets, sw.economy_rate, sw.bowling_average
            FROM vw_player_season_bowling sw
            WHERE sw.player_key IN (
                SELECT player_key FROM vw_player_cards
                WHERE bat_runs >= 300 OR bowl_wickets >= 25
            )
            ORDER BY sw.player_name, sw.season_year
            """,
        )

        phase_splits = query_records(
            conn,
            """
            SELECT ps.*
            FROM vw_player_phase_splits ps
            WHERE ps.player_key IN (
                SELECT player_key FROM vw_player_cards
                WHERE bat_runs >= 300 OR bowl_wickets >= 25
            )
            """,
        )

        seasons = query_records(
            conn,
            "SELECT season_year, season_label, match_count FROM dim_season ORDER BY season_year",
        )
        franchises = query_records(
            conn,
            "SELECT DISTINCT canonical_franchise FROM dim_team ORDER BY canonical_franchise",
        )

        benchmark_5 = query_records(
            conn,
            """
            SELECT player_name, primary_role, bat_innings, bat_not_outs, bat_runs,
                   bat_balls_faced, bat_average, bat_strike_rate, bat_fifties, bat_hundreds,
                   bowl_innings, bowl_wickets, bowl_economy
            FROM vw_player_cards
            WHERE player_name IN ('V Kohli', 'RG Sharma', 'MS Dhoni', 'DA Warner', 'JJ Bumrah')
            ORDER BY bat_runs DESC
            """,
        )

    payload = {
        "kpis": kpis,
        "seasons": seasons,
        "franchises": [f["canonical_franchise"] for f in franchises],
        "player_cards": player_cards,
        "season_batting_top": season_batting,
        "season_bowling_top": season_bowling,
        "player_season_bat": player_season_bat_all,
        "player_season_bowl": player_season_bowl_all,
        "phase_splits": phase_splits,
        "benchmark_5": benchmark_5,
    }
    out_json.write_text(json.dumps(payload), encoding="utf-8")
    out_js = out_json.with_suffix(".js")
    out_js.write_text("window.IPL_DASHBOARD_DATA = " + json.dumps(payload) + ";\n", encoding="utf-8")
    return payload


def main() -> None:
    parser = argparse.ArgumentParser(description="Verify SQL logic and export dashboard JSON.")
    parser.add_argument("--data-dir", type=Path, default=Path("data/processed"))
    parser.add_argument(
        "--dashboard-json",
        type=Path,
        default=Path("dashboard/data/ipl_dashboard_data.json"),
    )
    args = parser.parse_args()

    db_path = build_sqlite_db(args.data_dir)
    payload = export_dashboard_json(db_path, args.dashboard_json)
    print(f"SQLite verification DB built at {db_path}")
    print(f"Dashboard JSON exported to {args.dashboard_json} ({len(payload['player_cards'])} player cards)")
    print("\n=== 5-PLAYER BENCHMARK VERIFICATION ===")
    for row in payload["benchmark_5"]:
        print(row)


if __name__ == "__main__":
    main()
