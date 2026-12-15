-- =============================================================================
-- Project 21: IPL Player Performance Dashboard
-- Script: 03_data_quality_checks.sql
-- Purpose: Post-load Oracle SQL Data Quality & Reconciliation Audit Queries
-- =============================================================================

-- 1. Reconcile regular-innings batter runs between FACT_DELIVERIES and FACT_MATCH_BATTING
SELECT
    d.deliv_runs,
    b.match_bat_runs,
    (d.deliv_runs - b.match_bat_runs) AS diff_runs,
    CASE WHEN d.deliv_runs = b.match_bat_runs THEN 'PASS' ELSE 'FAIL' END AS status
FROM
    (SELECT SUM(runs_off_bat) AS deliv_runs FROM fact_deliveries WHERE is_super_over = 0) d
    CROSS JOIN
    (SELECT SUM(runs_scored) AS match_bat_runs FROM fact_match_batting) b;

-- 2. Check for negative runs, negative balls, or invalid innings
SELECT
    SUM(CASE WHEN runs_scored < 0 THEN 1 ELSE 0 END) AS neg_runs_rows,
    SUM(CASE WHEN balls_faced < 0 THEN 1 ELSE 0 END) AS neg_balls_rows,
    SUM(CASE WHEN is_not_out NOT IN (0, 1) THEN 1 ELSE 0 END) AS invalid_not_out_flags
FROM fact_match_batting;

-- 3. Edge Case Check: Not-out innings and undefeated batters (0 career dismissals)
SELECT
    COUNT(*) AS total_batting_innings,
    SUM(is_not_out) AS total_not_outs,
    SUM(CASE WHEN is_not_out = 0 THEN 1 ELSE 0 END) AS total_dismissals
FROM fact_match_batting;

SELECT
    p.player_name,
    COUNT(*) AS innings,
    SUM(f.runs_scored) AS runs,
    SUM(f.is_not_out) AS not_outs
FROM fact_match_batting f
JOIN dim_player p ON f.player_key = p.player_key
GROUP BY p.player_name
HAVING SUM(CASE WHEN f.is_not_out = 0 THEN 1 ELSE 0 END) = 0
ORDER BY runs DESC;

-- 4. Edge Case Check: Zero balls faced innings (e.g., diamond ducks / non-strikers)
SELECT
    COUNT(*) AS zero_ball_appearances,
    SUM(CASE WHEN is_not_out = 0 THEN 1 ELSE 0 END) AS diamond_ducks
FROM fact_match_batting
WHERE balls_faced = 0;

-- 5. Edge Case Check: Zero legal balls bowled spells (wides/no-balls only)
SELECT
    p.player_name,
    f.match_id,
    f.legal_balls,
    f.runs_conceded,
    f.wides_conceded,
    f.noballs_conceded
FROM fact_match_bowling f
JOIN dim_player p ON f.player_key = p.player_key
WHERE f.legal_balls = 0;

-- 6. Referential Integrity Audit (orphan check - should return 0 rows)
SELECT COUNT(*) AS orphan_batting_players
FROM fact_match_batting f
LEFT JOIN dim_player p ON f.player_key = p.player_key
WHERE p.player_key IS NULL;
