-- =============================================================================
-- Project 21: IPL Player Performance Dashboard
-- Script: 04_analytics_views.sql
-- Purpose: Oracle SQL Analytical Views for Batting, Bowling, Season, Phase, Cards
-- =============================================================================

-- 1. Career Batting Summary View (with NULLIF edge-case guards)
CREATE OR REPLACE VIEW vw_player_batting_career AS
SELECT
    p.player_key,
    p.player_name,
    p.primary_role,
    p.debut_season,
    p.last_season,
    COUNT(DISTINCT f.match_id)                                     AS matches_batted,
    COUNT(*)                                                       AS innings,
    SUM(f.is_not_out)                                              AS not_outs,
    SUM(CASE WHEN f.is_not_out = 0 THEN 1 ELSE 0 END)              AS dismissals,
    SUM(f.runs_scored)                                             AS runs,
    SUM(f.balls_faced)                                             AS balls_faced,
    MAX(f.runs_scored)                                             AS highest_score,
    SUM(f.fours)                                                   AS fours,
    SUM(f.sixes)                                                   AS sixes,
    SUM(f.dot_balls)                                               AS dot_balls,
    SUM(f.is_fifty)                                                AS fifties,
    SUM(f.is_hundred)                                              AS hundreds,
    ROUND(
        SUM(f.runs_scored) / NULLIF(SUM(CASE WHEN f.is_not_out = 0 THEN 1 ELSE 0 END), 0),
        2
    )                                                              AS batting_average,
    ROUND(
        (SUM(f.runs_scored) * 100.0) / NULLIF(SUM(f.balls_faced), 0),
        2
    )                                                              AS strike_rate,
    ROUND(
        ((SUM(f.fours) * 4 + SUM(f.sixes) * 6) * 100.0) / NULLIF(SUM(f.runs_scored), 0),
        2
    )                                                              AS boundary_pct
FROM fact_match_batting f
JOIN dim_player p ON f.player_key = p.player_key
GROUP BY
    p.player_key,
    p.player_name,
    p.primary_role,
    p.debut_season,
    p.last_season;

-- 2. Career Bowling Summary View (with NULLIF edge-case guards)
CREATE OR REPLACE VIEW vw_player_bowling_career AS
SELECT
    p.player_key,
    p.player_name,
    p.primary_role,
    COUNT(DISTINCT f.match_id)                                     AS matches_bowled,
    COUNT(*)                                                       AS innings_bowled,
    SUM(f.legal_balls)                                             AS legal_balls,
    TRUNC(SUM(f.legal_balls) / 6) || '.' || MOD(SUM(f.legal_balls), 6) AS overs_display,
    ROUND(SUM(f.legal_balls) / 6.0, 2)                             AS overs_decimal,
    SUM(f.runs_conceded)                                           AS runs_conceded,
    SUM(f.wickets_taken)                                           AS wickets,
    SUM(f.dot_balls_bowled)                                        AS dot_balls_bowled,
    SUM(f.wides_conceded)                                          AS wides,
    SUM(f.noballs_conceded)                                        AS noballs,
    SUM(f.is_four_wickets)                                         AS four_wickets,
    SUM(f.is_five_wickets)                                         AS five_wickets,
    ROUND(
        SUM(f.runs_conceded) / NULLIF(SUM(f.legal_balls) / 6.0, 0),
        2
    )                                                              AS economy_rate,
    ROUND(
        SUM(f.runs_conceded) / NULLIF(SUM(f.wickets_taken), 0),
        2
    )                                                              AS bowling_average,
    ROUND(
        SUM(f.legal_balls) / NULLIF(SUM(f.wickets_taken), 0),
        2
    )                                                              AS bowling_strike_rate,
    ROUND(
        (SUM(f.dot_balls_bowled) * 100.0) / NULLIF(SUM(f.legal_balls), 0),
        2
    )                                                              AS dot_ball_pct
FROM fact_match_bowling f
JOIN dim_player p ON f.player_key = p.player_key
GROUP BY
    p.player_key,
    p.player_name,
    p.primary_role;

-- 3. Season-by-Season Batting View with RANK() and DENSE_RANK()
CREATE OR REPLACE VIEW vw_player_season_batting AS
WITH season_agg AS (
    SELECT
        s.season_key,
        s.season_year,
        s.season_label,
        p.player_key,
        p.player_name,
        MAX(t.canonical_franchise)                                     AS primary_franchise,
        COUNT(*)                                                       AS innings,
        SUM(f.is_not_out)                                              AS not_outs,
        SUM(CASE WHEN f.is_not_out = 0 THEN 1 ELSE 0 END)              AS dismissals,
        SUM(f.runs_scored)                                             AS runs,
        SUM(f.balls_faced)                                             AS balls_faced,
        MAX(f.runs_scored)                                             AS highest_score,
        SUM(f.fours)                                                   AS fours,
        SUM(f.sixes)                                                   AS sixes,
        SUM(f.is_fifty)                                                AS fifties,
        SUM(f.is_hundred)                                              AS hundreds,
        ROUND(SUM(f.runs_scored) / NULLIF(SUM(CASE WHEN f.is_not_out = 0 THEN 1 ELSE 0 END), 0), 2) AS batting_average,
        ROUND((SUM(f.runs_scored) * 100.0) / NULLIF(SUM(f.balls_faced), 0), 2) AS strike_rate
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
        ORDER BY sa.runs DESC, NVL(sa.strike_rate, 0) DESC
    ) AS season_run_rank,
    DENSE_RANK() OVER (
        PARTITION BY sa.season_year
        ORDER BY sa.runs DESC
    ) AS season_run_dense_rank
FROM season_agg sa;

-- 4. Season-by-Season Bowling View with RANK() and DENSE_RANK()
CREATE OR REPLACE VIEW vw_player_season_bowling AS
WITH season_agg AS (
    SELECT
        s.season_key,
        s.season_year,
        s.season_label,
        p.player_key,
        p.player_name,
        MAX(t.canonical_franchise)                                     AS primary_franchise,
        COUNT(*)                                                       AS innings_bowled,
        SUM(f.legal_balls)                                             AS legal_balls,
        ROUND(SUM(f.legal_balls) / 6.0, 2)                             AS overs_decimal,
        SUM(f.runs_conceded)                                           AS runs_conceded,
        SUM(f.wickets_taken)                                           AS wickets,
        SUM(f.dot_balls_bowled)                                        AS dot_balls_bowled,
        ROUND(SUM(f.runs_conceded) / NULLIF(SUM(f.legal_balls) / 6.0, 0), 2) AS economy_rate,
        ROUND(SUM(f.runs_conceded) / NULLIF(SUM(f.wickets_taken), 0), 2)     AS bowling_average,
        ROUND(SUM(f.legal_balls) / NULLIF(SUM(f.wickets_taken), 0), 2)       AS bowling_strike_rate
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
        ORDER BY sa.wickets DESC, NVL(sa.economy_rate, 999) ASC
    ) AS season_wicket_rank,
    DENSE_RANK() OVER (
        PARTITION BY sa.season_year
        ORDER BY sa.wickets DESC
    ) AS season_wicket_dense_rank
FROM season_agg sa;

-- 5. Match-Phase Performance Splits (Powerplay / Middle / Death)
CREATE OR REPLACE VIEW vw_player_phase_splits AS
SELECT
    p.player_key,
    p.player_name,
    d.match_phase,
    COUNT(CASE WHEN d.is_batter_ball = 1 THEN 1 END)              AS balls_faced,
    SUM(d.runs_off_bat)                                           AS runs_scored,
    SUM(CASE WHEN d.runs_off_bat = 4 THEN 1 ELSE 0 END)           AS fours,
    SUM(CASE WHEN d.runs_off_bat = 6 THEN 1 ELSE 0 END)           AS sixes,
    SUM(CASE WHEN d.is_bowler_wicket = 1 AND d.dismissed_player_key = d.striker_key THEN 1 ELSE 0 END) AS dismissals,
    ROUND((SUM(d.runs_off_bat) * 100.0) / NULLIF(COUNT(CASE WHEN d.is_batter_ball = 1 THEN 1 END), 0), 2) AS strike_rate
FROM fact_deliveries d
JOIN dim_player p ON d.striker_key = p.player_key
WHERE d.is_super_over = 0
GROUP BY p.player_key, p.player_name, d.match_phase;

-- 6. Unified Player Cards View (Power BI Player Card & Comparison Page Source)
CREATE OR REPLACE VIEW vw_player_cards AS
SELECT
    p.player_key,
    p.player_name,
    p.primary_role,
    p.debut_season,
    p.last_season,
    NVL(bat.innings, 0)         AS bat_innings,
    NVL(bat.not_outs, 0)        AS bat_not_outs,
    NVL(bat.runs, 0)            AS bat_runs,
    NVL(bat.balls_faced, 0)     AS bat_balls_faced,
    NVL(bat.highest_score, 0)   AS bat_highest_score,
    bat.batting_average         AS bat_average,
    bat.strike_rate             AS bat_strike_rate,
    NVL(bat.fours, 0)           AS bat_fours,
    NVL(bat.sixes, 0)           AS bat_sixes,
    NVL(bat.fifties, 0)         AS bat_fifties,
    NVL(bat.hundreds, 0)        AS bat_hundreds,
    NVL(bowl.innings_bowled, 0) AS bowl_innings,
    NVL(bowl.legal_balls, 0)    AS bowl_legal_balls,
    bowl.overs_display          AS bowl_overs,
    NVL(bowl.runs_conceded, 0)  AS bowl_runs_conceded,
    NVL(bowl.wickets, 0)        AS bowl_wickets,
    bowl.economy_rate           AS bowl_economy,
    bowl.bowling_average        AS bowl_average,
    bowl.bowling_strike_rate    AS bowl_strike_rate,
    NVL(bowl.four_wickets, 0)   AS bowl_4w,
    NVL(bowl.five_wickets, 0)   AS bowl_5w
FROM dim_player p
LEFT JOIN vw_player_batting_career bat  ON p.player_key = bat.player_key
LEFT JOIN vw_player_bowling_career bowl ON p.player_key = bowl.player_key;
