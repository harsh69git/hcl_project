-- =============================================================================
-- Project 21: IPL Player Performance Dashboard
-- Script: 02_load_star_schema.sql
-- Purpose: Load Star Schema CSVs into Oracle via SQL*Loader / External Tables
--          or verify rows loaded by Python `src/load_oracle.py`.
-- =============================================================================

-- Option A: Run SQL*Loader from OS shell for each Star Schema CSV in data/processed/
--   sqlldr userid=ipl_user/password@//localhost:1521/XEPDB1 control=sql/oracle/ctl/dim_season.ctl
--   sqlldr userid=ipl_user/password@//localhost:1521/XEPDB1 control=sql/oracle/ctl/dim_venue.ctl
--   sqlldr userid=ipl_user/password@//localhost:1521/XEPDB1 control=sql/oracle/ctl/dim_team.ctl
--   sqlldr userid=ipl_user/password@//localhost:1521/XEPDB1 control=sql/oracle/ctl/dim_player.ctl
--   sqlldr userid=ipl_user/password@//localhost:1521/XEPDB1 control=sql/oracle/ctl/dim_match.ctl
--   sqlldr userid=ipl_user/password@//localhost:1521/XEPDB1 control=sql/oracle/ctl/fact_deliveries.ctl
--   sqlldr userid=ipl_user/password@//localhost:1521/XEPDB1 control=sql/oracle/ctl/fact_match_batting.ctl
--   sqlldr userid=ipl_user/password@//localhost:1521/XEPDB1 control=sql/oracle/ctl/fact_match_bowling.ctl
--
-- Option B: Run Python direct loader using python-oracledb:
--   python src/load_oracle.py --user ipl_user --password <pw> --dsn localhost:1521/XEPDB1

-- Post-load statistics gathering for optimal Oracle CBO query plans
BEGIN
    DBMS_STATS.GATHER_TABLE_STATS(USER, 'DIM_SEASON');
    DBMS_STATS.GATHER_TABLE_STATS(USER, 'DIM_VENUE');
    DBMS_STATS.GATHER_TABLE_STATS(USER, 'DIM_TEAM');
    DBMS_STATS.GATHER_TABLE_STATS(USER, 'DIM_PLAYER');
    DBMS_STATS.GATHER_TABLE_STATS(USER, 'DIM_MATCH');
    DBMS_STATS.GATHER_TABLE_STATS(USER, 'FACT_DELIVERIES');
    DBMS_STATS.GATHER_TABLE_STATS(USER, 'FACT_MATCH_BATTING');
    DBMS_STATS.GATHER_TABLE_STATS(USER, 'FACT_MATCH_BOWLING');
END;
/

-- Verify loaded row counts across all Star Schema tables
SELECT 'DIM_SEASON'         AS table_name, COUNT(*) AS row_count FROM dim_season
UNION ALL
SELECT 'DIM_VENUE'          AS table_name, COUNT(*) AS row_count FROM dim_venue
UNION ALL
SELECT 'DIM_TEAM'           AS table_name, COUNT(*) AS row_count FROM dim_team
UNION ALL
SELECT 'DIM_PLAYER'         AS table_name, COUNT(*) AS row_count FROM dim_player
UNION ALL
SELECT 'DIM_MATCH'          AS table_name, COUNT(*) AS row_count FROM dim_match
UNION ALL
SELECT 'FACT_DELIVERIES'    AS table_name, COUNT(*) AS row_count FROM fact_deliveries
UNION ALL
SELECT 'FACT_MATCH_BATTING' AS table_name, COUNT(*) AS row_count FROM fact_match_batting
UNION ALL
SELECT 'FACT_MATCH_BOWLING' AS table_name, COUNT(*) AS row_count FROM fact_match_bowling;
