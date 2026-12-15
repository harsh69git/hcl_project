"""Automated unit & integration tests for Project 21: IPL Player Performance Dashboard."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
import pandas as pd
import pytest

from src.etl_clean import (
    assign_match_phase,
    canonical_franchise,
    clean_deliveries,
    normalize_season_year,
    normalize_team_name,
    normalize_venue,
)


DATA_DIR = Path("data/processed")
DB_PATH = DATA_DIR / "ipl_analytics.db"


def test_season_and_team_normalization() -> None:
    assert normalize_season_year("2007/08") == 2008
    assert normalize_season_year("2009/10") == 2010
    assert normalize_season_year("2020/21") == 2020
    assert normalize_season_year("2024") == 2024

    assert normalize_team_name("Rising Pune Supergiants") == "Rising Pune Supergiant"
    assert canonical_franchise("Delhi Daredevils") == "Delhi Capitals"
    assert canonical_franchise("Kings XI Punjab") == "Punjab Kings"
    assert canonical_franchise("Royal Challengers Bangalore") == "Royal Challengers Bengaluru"
    assert normalize_venue("M.Chinnaswamy Stadium") == "M Chinnaswamy Stadium"


def test_match_phase_classification() -> None:
    assert assign_match_phase(0, 1) == "Powerplay"
    assert assign_match_phase(5, 2) == "Powerplay"
    assert assign_match_phase(6, 1) == "Middle"
    assert assign_match_phase(14, 2) == "Middle"
    assert assign_match_phase(15, 1) == "Death"
    assert assign_match_phase(19, 2) == "Death"
    assert assign_match_phase(0, 3) == "Super Over"


def test_cleaning_handles_null_extras_and_duplicates() -> None:
    sample = pd.DataFrame(
        [
            {
                "match_id": 1,
                "season": "2007/08",
                "start_date": "2008-04-18",
                "venue": "M.Chinnaswamy Stadium",
                "innings": 1,
                "ball": 0.1,
                "actual_delivery": 0.1,
                "batting_team": "Royal Challengers Bangalore",
                "bowling_team": "Kolkata Knight Riders",
                "striker": "SC Ganguly",
                "non_striker": "BB McCullum",
                "bowler": "P Kumar",
                "runs_off_bat": 0,
                "extras": 1,
                "wides": 1.0,
                "noballs": None,
                "byes": None,
                "legbyes": None,
                "penalty": None,
                "non_boundary": None,
                "wicket_type": None,
                "player_dismissed": None,
            },
            # Exact duplicate row
            {
                "match_id": 1,
                "season": "2007/08",
                "start_date": "2008-04-18",
                "venue": "M.Chinnaswamy Stadium",
                "innings": 1,
                "ball": 0.1,
                "actual_delivery": 0.1,
                "batting_team": "Royal Challengers Bangalore",
                "bowling_team": "Kolkata Knight Riders",
                "striker": "SC Ganguly",
                "non_striker": "BB McCullum",
                "bowler": "P Kumar",
                "runs_off_bat": 0,
                "extras": 1,
                "wides": 1.0,
                "noballs": None,
                "byes": None,
                "legbyes": None,
                "penalty": None,
                "non_boundary": None,
                "wicket_type": None,
                "player_dismissed": None,
            },
        ]
    )
    cleaned, qa = clean_deliveries(sample)
    assert len(cleaned) == 1
    assert qa["duplicate_delivery_rows_found"] == 1
    assert int(cleaned.loc[0, "is_batter_ball"]) == 0
    assert int(cleaned.loc[0, "is_legal_ball"]) == 0
    assert int(cleaned.loc[0, "noballs"]) == 0


@pytest.mark.skipif(not DB_PATH.exists(), reason="Processed SQLite DB not built yet")
def test_reconciliation_and_edge_cases_in_db() -> None:
    qa = json.loads((DATA_DIR / "data_quality_metrics.json").read_text(encoding="utf-8"))
    with sqlite3.connect(DB_PATH) as conn:
        deliv_runs = conn.execute(
            "SELECT SUM(runs_off_bat) FROM fact_deliveries WHERE is_super_over = 0"
        ).fetchone()[0]
        bat_runs = conn.execute("SELECT SUM(runs_scored) FROM fact_match_batting").fetchone()[0]
        assert deliv_runs == bat_runs == qa["total_bat_runs_reconciled"]

        # Test Case 1: Undefeated career batters have NULL batting_average (not 0 or error)
        undefeated = conn.execute(
            "SELECT COUNT(*) FROM vw_player_batting_career WHERE dismissals = 0 AND batting_average IS NULL"
        ).fetchone()[0]
        assert undefeated == qa["undefeated_career_batters"]
        assert undefeated > 0

        # Test Case 2: Zero-balls-faced batters have NULL strike_rate (no ZeroDivisionError)
        zero_ball_null_sr = conn.execute(
            "SELECT COUNT(*) FROM vw_player_batting_career WHERE balls_faced = 0 AND strike_rate IS NULL"
        ).fetchone()[0]
        assert zero_ball_null_sr > 0

        # Test Case 3: Ties in rank (2024 season 19-wicket 5-way tie)
        ties_2024 = conn.execute(
            """
            SELECT player_name, wickets, season_wicket_rank, season_wicket_dense_rank
            FROM vw_player_season_bowling
            WHERE season_year = 2024 AND wickets = 19
            ORDER BY season_wicket_rank
            """
        ).fetchall()
        assert len(ties_2024) == 5
        assert all(row[3] == 4 for row in ties_2024)
        assert [row[2] for row in ties_2024] == [4, 5, 6, 7, 8]


@pytest.mark.skipif(not DB_PATH.exists(), reason="Processed SQLite DB not built yet")
def test_five_benchmark_players() -> None:
    with sqlite3.connect(DB_PATH) as conn:
        rows = conn.execute(
            """
            SELECT player_name, bat_runs, bat_innings, bat_not_outs, bat_average, bat_strike_rate, bowl_wickets
            FROM vw_player_cards
            WHERE player_name IN ('V Kohli', 'RG Sharma', 'DA Warner', 'MS Dhoni', 'JJ Bumrah')
            """
        ).fetchall()
    by_name = {r[0]: r for r in rows}
    assert set(by_name.keys()) == {"V Kohli", "RG Sharma", "DA Warner", "MS Dhoni", "JJ Bumrah"}

    # Verify exact consistency of avg = runs / (innings - not_outs)
    for name, runs, inn, no, avg, sr, wkts in rows:
        dismissals = inn - no
        expected_avg = round(runs / dismissals, 2)
        assert abs(avg - expected_avg) <= 0.01, f"{name}: {avg} != {expected_avg}"
        assert sr > 0

    assert by_name["V Kohli"][1] == 9336
    assert by_name["MS Dhoni"][3] == 100
    assert by_name["JJ Bumrah"][6] == 187
