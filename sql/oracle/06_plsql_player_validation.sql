-- =============================================================================
-- Project 21: IPL Player Performance Dashboard
-- Script: 06_plsql_player_validation.sql
-- Purpose: PL/SQL Stored Package for Auditing Edge Cases & Comparing 2 Players
-- =============================================================================

CREATE OR REPLACE PACKAGE pkg_ipl_analytics AS
    -- Prints career summary and edge-case status for a given player
    PROCEDURE print_player_card(p_player_name IN VARCHAR2);

    -- Compares two players head-to-head across batting and bowling metrics
    PROCEDURE compare_players(
        p_player_a IN VARCHAR2,
        p_player_b IN VARCHAR2
    );

    -- Audits data integrity invariants and raises an error if reconciliation fails
    PROCEDURE run_integrity_audit;
END pkg_ipl_analytics;
/

CREATE OR REPLACE PACKAGE BODY pkg_ipl_analytics AS

    PROCEDURE print_player_card(p_player_name IN VARCHAR2) IS
        v_rec vw_player_cards%ROWTYPE;
    BEGIN
        SELECT *
        INTO v_rec
        FROM vw_player_cards
        WHERE player_name = p_player_name;

        DBMS_OUTPUT.PUT_LINE('=== IPL PLAYER CARD: ' || v_rec.player_name || ' ===');
        DBMS_OUTPUT.PUT_LINE('Role: ' || v_rec.primary_role || ' (' || v_rec.debut_season || '-' || v_rec.last_season || ')');
        DBMS_OUTPUT.PUT_LINE(
            'Batting -> Inn: ' || v_rec.bat_innings ||
            ', NO: ' || v_rec.bat_not_outs ||
            ', Runs: ' || v_rec.bat_runs ||
            ', Avg: ' || NVL(TO_CHAR(v_rec.bat_average), 'N/A (Undefeated)') ||
            ', SR: ' || NVL(TO_CHAR(v_rec.bat_strike_rate), 'N/A (0 Balls)')
        );
        DBMS_OUTPUT.PUT_LINE(
            'Bowling -> Inn: ' || v_rec.bowl_innings ||
            ', Overs: ' || NVL(v_rec.bowl_overs, '0.0') ||
            ', Wkts: ' || v_rec.bowl_wickets ||
            ', Econ: ' || NVL(TO_CHAR(v_rec.bowl_economy), 'N/A')
        );
    EXCEPTION
        WHEN NO_DATA_FOUND THEN
            DBMS_OUTPUT.PUT_LINE('Player not found: ' || p_player_name);
    END print_player_card;

    PROCEDURE compare_players(
        p_player_a IN VARCHAR2,
        p_player_b IN VARCHAR2
    ) IS
        v_a vw_player_cards%ROWTYPE;
        v_b vw_player_cards%ROWTYPE;
    BEGIN
        SELECT * INTO v_a FROM vw_player_cards WHERE player_name = p_player_a;
        SELECT * INTO v_b FROM vw_player_cards WHERE player_name = p_player_b;

        DBMS_OUTPUT.PUT_LINE('=== HEAD-TO-HEAD COMPARISON ===');
        DBMS_OUTPUT.PUT_LINE(RPAD('Metric', 20) || RPAD(v_a.player_name, 18) || v_b.player_name);
        DBMS_OUTPUT.PUT_LINE(RPAD('Runs', 20) || RPAD(v_a.bat_runs, 18) || v_b.bat_runs);
        DBMS_OUTPUT.PUT_LINE(RPAD('Bat Avg', 20) || RPAD(NVL(TO_CHAR(v_a.bat_average), 'N/A'), 18) || NVL(TO_CHAR(v_b.bat_average), 'N/A'));
        DBMS_OUTPUT.PUT_LINE(RPAD('Strike Rate', 20) || RPAD(NVL(TO_CHAR(v_a.bat_strike_rate), 'N/A'), 18) || NVL(TO_CHAR(v_b.bat_strike_rate), 'N/A'));
        DBMS_OUTPUT.PUT_LINE(RPAD('Wickets', 20) || RPAD(v_a.bowl_wickets, 18) || v_b.bowl_wickets);
        DBMS_OUTPUT.PUT_LINE(RPAD('Economy', 20) || RPAD(NVL(TO_CHAR(v_a.bowl_economy), 'N/A'), 18) || NVL(TO_CHAR(v_b.bowl_economy), 'N/A'));
    END compare_players;

    PROCEDURE run_integrity_audit IS
        v_deliv_runs NUMBER;
        v_bat_runs   NUMBER;
    BEGIN
        SELECT SUM(runs_off_bat) INTO v_deliv_runs FROM fact_deliveries WHERE is_super_over = 0;
        SELECT SUM(runs_scored)  INTO v_bat_runs   FROM fact_match_batting;

        IF v_deliv_runs <> v_bat_runs THEN
            RAISE_APPLICATION_ERROR(-20001, 'Reconciliation failed: deliveries=' || v_deliv_runs || ', batting=' || v_bat_runs);
        END IF;

        DBMS_OUTPUT.PUT_LINE('Integrity Audit PASSED. Reconciled runs = ' || v_bat_runs);
    END run_integrity_audit;

END pkg_ipl_analytics;
/

-- Example execution in SQL*Plus / SQL Developer:
-- SET SERVEROUTPUT ON;
-- EXEC pkg_ipl_analytics.run_integrity_audit;
-- EXEC pkg_ipl_analytics.print_player_card('V Kohli');
-- EXEC pkg_ipl_analytics.compare_players('V Kohli', 'RG Sharma');
