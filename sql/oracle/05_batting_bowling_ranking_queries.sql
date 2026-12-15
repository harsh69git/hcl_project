-- =============================================================================
-- Project 21: IPL Player Performance Dashboard
-- Script: 05_batting_bowling_ranking_queries.sql
-- Purpose: Core Analytical Queries (Rankings, Ties, Season Caps, 5-Player Check)
-- =============================================================================

-- 1. Career Top 15 Run Scorers (Demonstrating RANK vs DENSE_RANK tie handling)
SELECT
    player_name,
    innings,
    not_outs,
    runs,
    balls_faced,
    batting_average,
    strike_rate,
    hundreds,
    fifties,
    RANK() OVER (ORDER BY runs DESC) AS rank_competition,
    DENSE_RANK() OVER (ORDER BY runs DESC) AS rank_dense
FROM vw_player_batting_career
ORDER BY runs DESC, strike_rate DESC
FETCH FIRST 15 ROWS ONLY;

-- 2. Career Top 15 Wicket Takers (Demonstrating tie-breaking on economy rate)
SELECT
    player_name,
    innings_bowled,
    overs_display,
    wickets,
    runs_conceded,
    economy_rate,
    bowling_average,
    bowling_strike_rate,
    RANK() OVER (ORDER BY wickets DESC) AS rank_ties_allowed,
    RANK() OVER (ORDER BY wickets DESC, economy_rate ASC) AS rank_tiebroken
FROM vw_player_bowling_career
ORDER BY wickets DESC, economy_rate ASC
FETCH FIRST 15 ROWS ONLY;

-- 3. Explicit Demonstration of Ties in Rank (Season Runs / Wickets Ties)
SELECT
    season_year,
    player_name,
    runs,
    strike_rate,
    season_run_rank,
    season_run_dense_rank
FROM vw_player_season_batting
WHERE season_year >= 2020
  AND season_run_dense_rank <= 5
ORDER BY season_year DESC, season_run_rank ASC;

-- 4. Orange Cap Winners by Season (Top Batter per Season)
SELECT
    season_year,
    player_name AS orange_cap_winner,
    primary_franchise,
    innings,
    runs,
    batting_average,
    strike_rate,
    hundreds,
    fifties
FROM vw_player_season_batting
WHERE season_run_rank = 1
ORDER BY season_year DESC;

-- 5. Purple Cap Winners by Season (Top Bowler per Season)
SELECT
    season_year,
    player_name AS purple_cap_winner,
    primary_franchise,
    innings_bowled,
    overs_decimal,
    wickets,
    economy_rate,
    bowling_average
FROM vw_player_season_bowling
WHERE season_wicket_rank = 1
ORDER BY season_year DESC;

-- 6. Benchmark Verification Query for 5 Iconic IPL Players
SELECT
    player_name,
    primary_role,
    bat_innings,
    bat_not_outs,
    bat_runs,
    bat_balls_faced,
    bat_average,
    bat_strike_rate,
    bat_fifties,
    bat_hundreds,
    bowl_innings,
    bowl_wickets,
    bowl_economy
FROM vw_player_cards
WHERE player_name IN ('V Kohli', 'RG Sharma', 'MS Dhoni', 'DA Warner', 'JJ Bumrah')
ORDER BY bat_runs DESC;

-- 7. Qualified High-Impact Batters (Min 500 Balls Faced) Ranked by Strike Rate
SELECT
    player_name,
    innings,
    runs,
    balls_faced,
    batting_average,
    strike_rate,
    sixes,
    RANK() OVER (ORDER BY strike_rate DESC) AS sr_rank
FROM vw_player_batting_career
WHERE balls_faced >= 500
ORDER BY strike_rate DESC
FETCH FIRST 15 ROWS ONLY;

-- 8. Qualified Economical Bowlers (Min 480 Legal Balls / 80 Overs) Ranked by Economy
SELECT
    player_name,
    innings_bowled,
    overs_display,
    wickets,
    economy_rate,
    bowling_strike_rate,
    dot_ball_pct,
    RANK() OVER (ORDER BY economy_rate ASC) AS econ_rank
FROM vw_player_bowling_career
WHERE legal_balls >= 480
ORDER BY economy_rate ASC
FETCH FIRST 15 ROWS ONLY;
