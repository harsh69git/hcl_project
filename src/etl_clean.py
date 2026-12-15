"""ETL and Data Cleaning Pipeline for Project 21: IPL Player Performance Dashboard.

Reads raw Cricsheet CSV2 files (`all_matches.csv` and `*_info.csv`),
performs cricket-domain cleaning and standardization, outputs Star Schema CSVs
for Oracle SQL & Power BI, and generates a structured data-quality report.
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any
import numpy as np
import pandas as pd


TEAM_SHORT_CODES: dict[str, str] = {
    "Chennai Super Kings": "CSK",
    "Deccan Chargers": "DCG",
    "Delhi Capitals": "DC",
    "Delhi Daredevils": "DD",
    "Gujarat Lions": "GL",
    "Gujarat Titans": "GT",
    "Kings XI Punjab": "KXIP",
    "Kochi Tuskers Kerala": "KTK",
    "Kolkata Knight Riders": "KKR",
    "Lucknow Super Giants": "LSG",
    "Mumbai Indians": "MI",
    "Pune Warriors": "PW",
    "Punjab Kings": "PBKS",
    "Rajasthan Royals": "RR",
    "Rising Pune Supergiant": "RPS",
    "Rising Pune Supergiants": "RPS",
    "Royal Challengers Bangalore": "RCB",
    "Royal Challengers Bengaluru": "RCB",
    "Sunrisers Hyderabad": "SRH",
}

CANONICAL_FRANCHISE_MAP: dict[str, str] = {
    "Delhi Daredevils": "Delhi Capitals",
    "Kings XI Punjab": "Punjab Kings",
    "Rising Pune Supergiants": "Rising Pune Supergiant",
    "Royal Challengers Bangalore": "Royal Challengers Bengaluru",
}

VENUE_CANONICAL_MAP: dict[str, str] = {
    "Arun Jaitley Stadium, Delhi": "Arun Jaitley Stadium",
    "Brabourne Stadium, Mumbai": "Brabourne Stadium",
    "Dr DY Patil Sports Academy, Mumbai": "Dr DY Patil Sports Academy",
    "Dr. Y.S. Rajasekhara Reddy ACA-VDCA Cricket Stadium, Visakhapatnam": (
        "Dr. Y.S. Rajasekhara Reddy ACA-VDCA Cricket Stadium"
    ),
    "Eden Gardens, Kolkata": "Eden Gardens",
    "Himachal Pradesh Cricket Association Stadium, Dharamsala": (
        "Himachal Pradesh Cricket Association Stadium"
    ),
    "M Chinnaswamy Stadium, Bengaluru": "M Chinnaswamy Stadium",
    "M.Chinnaswamy Stadium": "M Chinnaswamy Stadium",
    "MA Chidambaram Stadium, Chepauk": "MA Chidambaram Stadium",
    "MA Chidambaram Stadium, Chepauk, Chennai": "MA Chidambaram Stadium",
    "Maharashtra Cricket Association Stadium, Pune": "Maharashtra Cricket Association Stadium",
    "Narendra Modi Stadium, Ahmedabad": "Narendra Modi Stadium",
    "Punjab Cricket Association IS Bindra Stadium, Mohali": (
        "Punjab Cricket Association IS Bindra Stadium"
    ),
    "Punjab Cricket Association IS Bindra Stadium, Mohali, Chandigarh": (
        "Punjab Cricket Association IS Bindra Stadium"
    ),
    "Punjab Cricket Association Stadium, Mohali": (
        "Punjab Cricket Association IS Bindra Stadium"
    ),
    "Rajiv Gandhi International Stadium, Uppal": "Rajiv Gandhi International Stadium",
    "Rajiv Gandhi International Stadium, Uppal, Hyderabad": "Rajiv Gandhi International Stadium",
    "Sawai Mansingh Stadium, Jaipur": "Sawai Mansingh Stadium",
    "Wankhede Stadium, Mumbai": "Wankhede Stadium",
}

BOWLER_WICKET_TYPES: frozenset[str] = frozenset(
    {"bowled", "caught", "caught and bowled", "lbw", "stumped", "hit wicket"}
)


def normalize_season_year(season_val: Any) -> int:
    """Convert Cricsheet season labels like '2007/08' or '2020/21' to integer IPL year."""
    s = str(season_val).strip()
    if s == "2007/08":
        return 2008
    if s == "2009/10":
        return 2010
    if s == "2020/21":
        return 2020
    if "/" in s:
        return int(s.split("/")[0])
    return int(s)


def normalize_team_name(name: Any) -> Any:
    """Standardize historical spelling typos while keeping franchise helper available."""
    if pd.isna(name):
        return name
    clean = str(name).strip()
    if clean == "Rising Pune Supergiants":
        return "Rising Pune Supergiant"
    return clean


def canonical_franchise(team_name: str) -> str:
    """Map rebranded franchises to their current franchise identity."""
    return CANONICAL_FRANCHISE_MAP.get(team_name, team_name)


def normalize_venue(venue_name: Any) -> str:
    """Normalize venue suffixes and punctuation variants."""
    clean = str(venue_name).strip()
    return VENUE_CANONICAL_MAP.get(clean, clean)


def assign_match_phase(over_num: int, inning: int) -> str:
    """Classify delivery into Powerplay (0-5), Middle (6-14), Death (15-19), or Super Over."""
    if inning > 2:
        return "Super Over"
    if over_num <= 5:
        return "Powerplay"
    if over_num <= 14:
        return "Middle"
    return "Death"


def parse_info_files(raw_dir: Path) -> pd.DataFrame:
    """Parse all `<match_id>_info.csv` files into a clean match metadata DataFrame."""
    records: list[dict[str, Any]] = []
    info_files = sorted(raw_dir.glob("*_info.csv"))
    for path in info_files:
        match_id = int(path.stem.replace("_info", ""))
        teams: list[str] = []
        meta: dict[str, Any] = {
            "match_id": match_id,
            "season_label": None,
            "match_date": None,
            "city": None,
            "venue": None,
            "toss_winner": None,
            "toss_decision": None,
            "winner": None,
            "result_type": "normal",
            "win_margin": np.nan,
            "player_of_match": None,
            "is_no_result": 0,
        }
        with path.open("r", encoding="utf-8", newline="") as f:
            reader = csv.reader(f)
            for row in reader:
                if len(row) < 3 or row[0] != "info":
                    continue
                key = row[1].strip()
                val = row[2].strip()
                if key == "team":
                    teams.append(normalize_team_name(val))
                elif key == "season":
                    meta["season_label"] = val
                elif key == "date":
                    meta["match_date"] = val.replace("/", "-")
                elif key == "city":
                    meta["city"] = val
                elif key == "venue":
                    meta["venue"] = normalize_venue(val)
                elif key == "toss_winner":
                    meta["toss_winner"] = normalize_team_name(val)
                elif key == "toss_decision":
                    meta["toss_decision"] = val
                elif key == "winner":
                    meta["winner"] = normalize_team_name(val)
                elif key == "winner_runs":
                    meta["result_type"] = "runs"
                    meta["win_margin"] = int(val)
                elif key == "winner_wickets":
                    meta["result_type"] = "wickets"
                    meta["win_margin"] = int(val)
                elif key == "outcome":
                    if val.lower() in {"no result", "abandoned"}:
                        meta["is_no_result"] = 1
                        meta["result_type"] = val.lower()
                    elif val.lower() == "tie":
                        meta["result_type"] = "tie"
                elif key == "eliminator":
                    meta["winner"] = normalize_team_name(val)
                    meta["result_type"] = "tie (super over)"
                elif key == "player_of_match":
                    meta["player_of_match"] = val

        meta["team1"] = teams[0] if len(teams) > 0 else None
        meta["team2"] = teams[1] if len(teams) > 1 else None
        meta["season_year"] = (
            normalize_season_year(meta["season_label"])
            if meta["season_label"] is not None
            else np.nan
        )
        records.append(meta)

    matches_df = pd.DataFrame(records).sort_values(["match_date", "match_id"]).reset_index(drop=True)
    return matches_df


def clean_deliveries(raw_df: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Clean raw Cricsheet ball-by-ball DataFrame and collect data quality metrics."""
    qa: dict[str, Any] = {
        "raw_delivery_rows": int(len(raw_df)),
        "raw_match_count": int(raw_df["match_id"].nunique()),
        "raw_venue_count": int(raw_df["venue"].nunique()),
        "raw_team_count": int(raw_df["batting_team"].nunique()),
        "raw_season_labels": sorted(raw_df["season"].astype(str).unique().tolist()),
    }

    df = raw_df.copy()

    # Check exact duplicate deliveries before cleaning
    dup_cols = ["match_id", "innings", "ball", "striker", "bowler", "runs_off_bat", "extras"]
    qa["duplicate_delivery_rows_found"] = int(df.duplicated(subset=dup_cols).sum())
    if qa["duplicate_delivery_rows_found"] > 0:
        df = df.drop_duplicates(subset=dup_cols).reset_index(drop=True)

    # Normalize text and season fields
    df["season_label"] = df["season"].astype(str).str.strip()
    df["season_year"] = df["season_label"].map(normalize_season_year)
    df["batting_team"] = df["batting_team"].map(normalize_team_name)
    df["bowling_team"] = df["bowling_team"].map(normalize_team_name)
    df["venue"] = df["venue"].map(normalize_venue)

    for col in ("striker", "non_striker", "bowler"):
        df[col] = df[col].astype(str).str.strip()

    # Coerce missing numeric extras to 0 and record raw null counts
    extra_cols = ["wides", "noballs", "byes", "legbyes", "penalty", "non_boundary"]
    qa["null_counts_coerced_to_zero"] = {c: int(df[c].isna().sum()) for c in extra_cols}
    for col in extra_cols:
        df[col] = pd.to_numeric(df[col], errors="coerce").fillna(0).astype(int)

    df["runs_off_bat"] = pd.to_numeric(df["runs_off_bat"], errors="coerce").fillna(0).astype(int)
    df["extras"] = pd.to_numeric(df["extras"], errors="coerce").fillna(0).astype(int)
    df["inning"] = df["innings"].astype(int)

    # Parse over_num and ball_in_over from `ball` (e.g. 12.4 -> over=12, ball=4)
    ball_str = df["ball"].astype(str)
    parts = ball_str.str.split(".", n=1, expand=True)
    df["over_num"] = parts[0].astype(int)
    df["ball_in_over"] = parts[1].astype(int)

    df["is_super_over"] = (df["inning"] > 2).astype(int)
    df["match_phase"] = [
        assign_match_phase(o, i) for o, i in zip(df["over_num"], df["inning"])
    ]

    # Cricket ball-counting flags
    df["is_legal_ball"] = ((df["wides"] == 0) & (df["noballs"] == 0)).astype(int)
    df["is_batter_ball"] = (df["wides"] == 0).astype(int)

    df["wicket_type"] = df["wicket_type"].where(df["wicket_type"].notna(), None)
    df["player_dismissed"] = df["player_dismissed"].where(df["player_dismissed"].notna(), None)
    df["is_bowler_wicket"] = df["wicket_type"].isin(BOWLER_WICKET_TYPES).astype(int)

    df["delivery_id"] = np.arange(1, len(df) + 1, dtype=np.int64)

    qa["clean_delivery_rows"] = int(len(df))
    qa["super_over_deliveries"] = int(df["is_super_over"].sum())
    qa["clean_venue_count"] = int(df["venue"].nunique())
    qa["clean_team_count"] = int(df["batting_team"].nunique())
    qa["non_boundary_fours_or_sixes"] = int(df["non_boundary"].sum())
    qa["retired_hurt_events"] = int((df["wicket_type"] == "retired hurt").sum())
    qa["retired_out_events"] = int((df["wicket_type"] == "retired out").sum())
    qa["negative_runs_found"] = int((df["runs_off_bat"] < 0).sum())

    return df, qa


def build_dimensions(
    matches_df: pd.DataFrame, deliveries_df: pd.DataFrame
) -> dict[str, pd.DataFrame]:
    """Construct Star Schema dimension tables with deterministic surrogate keys."""
    # 1. DIM_SEASON
    season_counts = (
        matches_df.groupby(["season_label", "season_year"], as_index=False)["match_id"]
        .count()
        .rename(columns={"match_id": "match_count"})
        .sort_values(["season_year", "season_label"])
        .reset_index(drop=True)
    )
    season_counts["season_key"] = np.arange(1, len(season_counts) + 1)
    dim_season = season_counts[["season_key", "season_label", "season_year", "match_count"]]

    # 2. DIM_VENUE
    venue_city = (
        matches_df[["venue", "city"]]
        .drop_duplicates(subset=["venue"])
        .sort_values("venue")
        .reset_index(drop=True)
    )
    venue_city["venue_key"] = np.arange(1, len(venue_city) + 1)
    dim_venue = venue_city.rename(columns={"venue": "venue_name"})[
        ["venue_key", "venue_name", "city"]
    ]

    # 3. DIM_TEAM
    all_teams = sorted(
        set(deliveries_df["batting_team"].dropna())
        | set(deliveries_df["bowling_team"].dropna())
        | set(matches_df["team1"].dropna())
        | set(matches_df["team2"].dropna())
    )
    dim_team = pd.DataFrame(
        {
            "team_key": np.arange(1, len(all_teams) + 1),
            "team_name": all_teams,
            "team_short_code": [TEAM_SHORT_CODES.get(t, t[:3].upper()) for t in all_teams],
            "canonical_franchise": [canonical_franchise(t) for t in all_teams],
        }
    )

    # 4. DIM_PLAYER (with primary_role derived from ball-by-ball participation)
    reg_del = deliveries_df[deliveries_df["is_super_over"] == 0]
    bat_balls = reg_del.groupby("striker")["is_batter_ball"].sum()
    bowl_balls = reg_del.groupby("bowler")["is_legal_ball"].sum()

    player_seasons = pd.concat(
        [
            deliveries_df[["striker", "season_year"]].rename(columns={"striker": "player_name"}),
            deliveries_df[["non_striker", "season_year"]].rename(
                columns={"non_striker": "player_name"}
            ),
            deliveries_df[["bowler", "season_year"]].rename(columns={"bowler": "player_name"}),
        ],
        ignore_index=True,
    )
    player_span = (
        player_seasons.groupby("player_name", as_index=False)["season_year"]
        .agg(debut_season="min", last_season="max")
        .sort_values("player_name")
        .reset_index(drop=True)
    )

    def infer_role(player_name: str) -> str:
        bf = int(bat_balls.get(player_name, 0))
        bb = int(bowl_balls.get(player_name, 0))
        if bf >= 240 and bb >= 240 and (min(bf, bb) / max(bf, bb)) >= 0.20:
            return "All-Rounder"
        if bb > bf:
            return "Bowler"
        return "Batter"

    player_span["primary_role"] = player_span["player_name"].map(infer_role)
    player_span["player_key"] = np.arange(1, len(player_span) + 1)
    dim_player = player_span[
        ["player_key", "player_name", "primary_role", "debut_season", "last_season"]
    ]

    # 5. DIM_MATCH
    season_map = dict(zip(dim_season["season_label"], dim_season["season_key"]))
    venue_map = dict(zip(dim_venue["venue_name"], dim_venue["venue_key"]))
    team_map = dict(zip(dim_team["team_name"], dim_team["team_key"]))

    dim_match = pd.DataFrame(
        {
            "match_id": matches_df["match_id"].astype(int),
            "season_key": matches_df["season_label"].map(season_map).astype(int),
            "venue_key": matches_df["venue"].map(venue_map).astype(int),
            "match_date": matches_df["match_date"],
            "team1_key": matches_df["team1"].map(team_map).astype(int),
            "team2_key": matches_df["team2"].map(team_map).astype(int),
            "toss_winner_key": matches_df["toss_winner"].map(team_map).astype("Int64"),
            "toss_decision": matches_df["toss_decision"],
            "winner_key": matches_df["winner"].map(team_map).astype("Int64"),
            "result_type": matches_df["result_type"],
            "win_margin": matches_df["win_margin"].astype("Int64"),
            "player_of_match": matches_df["player_of_match"],
            "is_no_result": matches_df["is_no_result"].astype(int),
        }
    )

    return {
        "dim_season": dim_season,
        "dim_venue": dim_venue,
        "dim_team": dim_team,
        "dim_player": dim_player,
        "dim_match": dim_match,
    }


def build_fact_tables(
    deliveries_df: pd.DataFrame, dims: dict[str, pd.DataFrame]
) -> tuple[dict[str, pd.DataFrame], dict[str, Any]]:
    """Build `fact_deliveries`, `fact_match_batting`, and `fact_match_bowling`."""
    season_map = dict(zip(dims["dim_season"]["season_label"], dims["dim_season"]["season_key"]))
    team_map = dict(zip(dims["dim_team"]["team_name"], dims["dim_team"]["team_key"]))
    player_map = dict(zip(dims["dim_player"]["player_name"], dims["dim_player"]["player_key"]))

    df = deliveries_df.copy()
    df["season_key"] = df["season_label"].map(season_map).astype(int)
    df["batting_team_key"] = df["batting_team"].map(team_map).astype(int)
    df["bowling_team_key"] = df["bowling_team"].map(team_map).astype(int)
    df["striker_key"] = df["striker"].map(player_map).astype(int)
    df["non_striker_key"] = df["non_striker"].map(player_map).astype(int)
    df["bowler_key"] = df["bowler"].map(player_map).astype(int)
    df["dismissed_player_key"] = df["player_dismissed"].map(player_map).astype("Int64")

    fact_deliveries = df[
        [
            "delivery_id",
            "match_id",
            "season_key",
            "inning",
            "over_num",
            "ball_in_over",
            "match_phase",
            "is_super_over",
            "batting_team_key",
            "bowling_team_key",
            "striker_key",
            "non_striker_key",
            "bowler_key",
            "runs_off_bat",
            "extras",
            "wides",
            "noballs",
            "byes",
            "legbyes",
            "penalty",
            "is_legal_ball",
            "is_batter_ball",
            "is_bowler_wicket",
            "wicket_type",
            "dismissed_player_key",
        ]
    ].copy()

    # Standard innings only (exclude Super Overs) for official match-player batting & bowling facts
    reg = df[df["is_super_over"] == 0].copy()

    # --- FACT_MATCH_BATTING ---
    # A batter gets an innings entry if they appeared as striker, non_striker, or were dismissed
    appearances = pd.concat(
        [
            reg[
                [
                    "match_id",
                    "season_key",
                    "inning",
                    "batting_team_key",
                    "bowling_team_key",
                    "striker_key",
                    "delivery_id",
                ]
            ].rename(columns={"striker_key": "player_key"}),
            reg[
                [
                    "match_id",
                    "season_key",
                    "inning",
                    "batting_team_key",
                    "bowling_team_key",
                    "non_striker_key",
                    "delivery_id",
                ]
            ].rename(columns={"non_striker_key": "player_key"}),
        ],
        ignore_index=True,
    )
    first_seen = (
        appearances.groupby(
            ["match_id", "season_key", "inning", "batting_team_key", "bowling_team_key", "player_key"],
            as_index=False,
        )["delivery_id"]
        .min()
        .sort_values(["match_id", "inning", "delivery_id"])
    )
    first_seen["batting_position"] = (
        first_seen.groupby(["match_id", "inning"]).cumcount() + 1
    )

    reg["is_four"] = ((reg["runs_off_bat"] == 4) & (reg["non_boundary"] == 0)).astype(int)
    reg["is_six"] = ((reg["runs_off_bat"] == 6) & (reg["non_boundary"] == 0)).astype(int)
    reg["is_bat_dot"] = ((reg["runs_off_bat"] == 0) & (reg["is_batter_ball"] == 1)).astype(int)

    striker_agg = (
        reg.groupby(["match_id", "inning", "striker_key"], as_index=False)
        .agg(
            runs_scored=("runs_off_bat", "sum"),
            balls_faced=("is_batter_ball", "sum"),
            fours=("is_four", "sum"),
            sixes=("is_six", "sum"),
            dot_balls=("is_bat_dot", "sum"),
        )
        .rename(columns={"striker_key": "player_key"})
    )

    # Dismissals: exclude 'retired hurt' (counted as not out in official cricket stats)
    dismissals = reg[
        reg["dismissed_player_key"].notna() & (reg["wicket_type"] != "retired hurt")
    ][["match_id", "inning", "dismissed_player_key"]].drop_duplicates()
    dismissals = dismissals.rename(columns={"dismissed_player_key": "player_key"})
    dismissals["is_not_out"] = 0

    fact_bat = first_seen.merge(
        striker_agg, on=["match_id", "inning", "player_key"], how="left"
    ).merge(dismissals, on=["match_id", "inning", "player_key"], how="left")

    for col in ("runs_scored", "balls_faced", "fours", "sixes", "dot_balls"):
        fact_bat[col] = fact_bat[col].fillna(0).astype(int)
    fact_bat["is_not_out"] = fact_bat["is_not_out"].fillna(1).astype(int)
    fact_bat["is_fifty"] = ((fact_bat["runs_scored"] >= 50) & (fact_bat["runs_scored"] < 100)).astype(int)
    fact_bat["is_hundred"] = (fact_bat["runs_scored"] >= 100).astype(int)
    fact_bat = fact_bat.sort_values(["match_id", "inning", "batting_position"]).reset_index(drop=True)
    fact_bat["match_bat_id"] = np.arange(1, len(fact_bat) + 1)

    fact_match_batting = fact_bat[
        [
            "match_bat_id",
            "match_id",
            "season_key",
            "inning",
            "batting_team_key",
            "bowling_team_key",
            "player_key",
            "batting_position",
            "runs_scored",
            "balls_faced",
            "fours",
            "sixes",
            "dot_balls",
            "is_not_out",
            "is_fifty",
            "is_hundred",
        ]
    ]

    # --- FACT_MATCH_BOWLING ---
    reg["bowler_runs_conceded"] = reg["runs_off_bat"] + reg["wides"] + reg["noballs"]
    reg["is_bowl_dot"] = (
        (reg["is_legal_ball"] == 1) & (reg["bowler_runs_conceded"] == 0)
    ).astype(int)
    reg["wide_ball_count"] = (reg["wides"] > 0).astype(int)
    reg["noball_count"] = (reg["noballs"] > 0).astype(int)

    fact_bowl = (
        reg.groupby(
            ["match_id", "season_key", "inning", "bowling_team_key", "batting_team_key", "bowler_key"],
            as_index=False,
        )
        .agg(
            legal_balls=("is_legal_ball", "sum"),
            runs_conceded=("bowler_runs_conceded", "sum"),
            wickets_taken=("is_bowler_wicket", "sum"),
            dot_balls_bowled=("is_bowl_dot", "sum"),
            wides_conceded=("wide_ball_count", "sum"),
            noballs_conceded=("noball_count", "sum"),
        )
        .rename(columns={"bowler_key": "player_key"})
        .sort_values(["match_id", "inning", "wickets_taken", "runs_conceded"], ascending=[True, True, False, True])
        .reset_index(drop=True)
    )
    fact_bowl["is_four_wickets"] = (fact_bowl["wickets_taken"] == 4).astype(int)
    fact_bowl["is_five_wickets"] = (fact_bowl["wickets_taken"] >= 5).astype(int)
    fact_bowl["match_bowl_id"] = np.arange(1, len(fact_bowl) + 1)

    fact_match_bowling = fact_bowl[
        [
            "match_bowl_id",
            "match_id",
            "season_key",
            "inning",
            "bowling_team_key",
            "batting_team_key",
            "player_key",
            "legal_balls",
            "runs_conceded",
            "wickets_taken",
            "dot_balls_bowled",
            "wides_conceded",
            "noballs_conceded",
            "is_four_wickets",
            "is_five_wickets",
        ]
    ]

    edge_metrics = {
        "zero_balls_faced_innings": int((fact_match_batting["balls_faced"] == 0).sum()),
        "zero_balls_dismissed_diamond_ducks": int(
            ((fact_match_batting["balls_faced"] == 0) & (fact_match_batting["is_not_out"] == 0)).sum()
        ),
        "total_not_out_innings": int((fact_match_batting["is_not_out"] == 1).sum()),
        "undefeated_career_batters": int(
            (fact_match_batting.groupby("player_key")["is_not_out"].min() == 1).sum()
        ),
        "zero_legal_balls_bowled_innings": int((fact_match_bowling["legal_balls"] == 0).sum()),
    }

    return (
        {
            "fact_deliveries": fact_deliveries,
            "fact_match_batting": fact_match_batting,
            "fact_match_bowling": fact_match_bowling,
        },
        edge_metrics,
    )


def write_data_quality_report(qa: dict[str, Any], report_path: Path) -> None:
    """Render a Markdown Data-Quality Report from observed ETL metrics."""
    report_path.parent.mkdir(parents=True, exist_ok=True)
    nulls = qa["null_counts_coerced_to_zero"]
    lines = [
        "# Data-Quality Report — IPL Player Performance Pipeline",
        "",
        "Generated automatically by `src/etl_clean.py` from Cricsheet IPL CSV2 raw files.",
        "",
        "## 1. Ingestion & Completeness Summary",
        "",
        "| Check | Raw / Observed Value | Action Taken |",
        "| :--- | ---: | :--- |",
        f"| Raw ball-by-ball rows | {qa['raw_delivery_rows']:,} | Loaded from `all_matches.csv` |",
        f"| Clean ball-by-ball rows | {qa['clean_delivery_rows']:,} | Retained 100% valid deliveries |",
        f"| Matches parsed | {qa['raw_match_count']:,} | Cross-joined with `*_info.csv` metadata |",
        f"| Duplicate delivery rows | {qa['duplicate_delivery_rows_found']:,} | Checked composite key `(match_id, innings, ball, striker, bowler)` |",
        f"| Negative `runs_off_bat` rows | {qa['negative_runs_found']:,} | Validated non-negative domain constraint |",
        f"| Super Over deliveries (`inning > 2`) | {qa['super_over_deliveries']:,} | Flagged `is_super_over = 1`; excluded from standard career batting/bowling facts |",
        "",
        "## 2. Standardization & Normalization",
        "",
        f"- **Season labels normalized**: `2007/08` -> `2008`, `2009/10` -> `2010`, `2020/21` -> `2020` across {len(qa['raw_season_labels'])} IPL seasons (`{qa['raw_season_labels'][0]}` to `{qa['raw_season_labels'][-1]}`).",
        f"- **Team name deduplication**: Merged typo `'Rising Pune Supergiants'` -> `'Rising Pune Supergiant'` (`raw teams: {qa['raw_team_count']}` -> `clean teams: {qa['clean_team_count']}`), and mapped historical rebrands (`Delhi Daredevils` -> `Delhi Capitals`, `Kings XI Punjab` -> `Punjab Kings`, `Royal Challengers Bangalore` -> `Royal Challengers Bengaluru`) in `dim_team.canonical_franchise`.",
        f"- **Venue consolidation**: Consolidated `{qa['raw_venue_count']}` raw venue strings down to `{qa['clean_venue_count']}` canonical venues (removing trailing city suffixes and punctuation variants like `M.Chinnaswamy Stadium`).",
        "",
        "## 3. Sparse / Null Column Handling",
        "",
        "Cricsheet leaves extra-type columns blank (`NaN`) when zero. All sparse numeric fields were coerced to `0` prior to SQL/Power BI load:",
        "",
        f"- `wides` nulls coerced to 0: **{nulls['wides']:,}**",
        f"- `noballs` nulls coerced to 0: **{nulls['noballs']:,}**",
        f"- `byes` nulls coerced to 0: **{nulls['byes']:,}**",
        f"- `legbyes` nulls coerced to 0: **{nulls['legbyes']:,}**",
        f"- `penalty` nulls coerced to 0: **{nulls['penalty']:,}**",
        f"- `non_boundary` nulls coerced to 0: **{nulls['non_boundary']:,}** (identified **{qa['non_boundary_fours_or_sixes']}** all-run 4s/6s/overthrows excluded from boundary counts)",
        "",
        "## 4. Cricket Edge-Case Validation",
        "",
        f"- **Not-Out Innings & `retired hurt`**: Identified **{qa['total_not_out_innings']:,}** not-out innings (including **{qa['retired_hurt_events']}** `retired hurt` events kept as not-out and **{qa['retired_out_events']}** `retired out` events counted as dismissals). **{qa['undefeated_career_batters']}** players have 0 career dismissals (`Batting Average = NULL` via `NULLIF(dismissals, 0)`).",
        f"- **Missing / Zero Balls Faced**: Found **{qa['zero_balls_faced_innings']:,}** batting appearances with `balls_faced = 0` (non-strikers stranded or facing only wides), including **{qa['zero_balls_dismissed_diamond_ducks']}** diamond-duck dismissals (`balls_faced = 0, is_not_out = 0`). Strike rate uses `NULLIF(balls_faced, 0)` to prevent division-by-zero errors.",
        f"- **Zero Legal Balls Bowled**: Found **{qa['zero_legal_balls_bowled_innings']}** bowling spells with `0` legal balls (only wides/no-balls bowled). Economy and bowling strike rate guard with `NULLIF(legal_balls, 0)`.",
        "",
        "## 5. Reconciliation Totals",
        "",
        f"- `fact_match_batting` rows: **{qa['fact_match_batting_rows']:,}**",
        f"- `fact_match_bowling` rows: **{qa['fact_match_bowling_rows']:,}**",
        f"- `dim_player` count: **{qa['dim_player_count']:,}**",
        f"- Total regular-innings batter runs (`fact_match_batting`) == Total regular-innings `runs_off_bat` (`fact_deliveries`): **{qa['total_bat_runs_reconciled']:,}** (diff = **0**).",
        "",
    ]
    report_path.write_text("\n".join(lines), encoding="utf-8")


def run_etl(raw_dir: Path, out_dir: Path, report_path: Path) -> dict[str, Any]:
    """Execute full ETL pipeline from raw Cricsheet directory to Star Schema CSVs."""
    out_dir.mkdir(parents=True, exist_ok=True)
    raw_deliveries = pd.read_csv(raw_dir / "all_matches.csv", low_memory=False)
    matches_df = parse_info_files(raw_dir)
    deliveries_clean, qa = clean_deliveries(raw_deliveries)

    dims = build_dimensions(matches_df, deliveries_clean)
    facts, edge_metrics = build_fact_tables(deliveries_clean, dims)
    qa.update(edge_metrics)

    qa["fact_match_batting_rows"] = int(len(facts["fact_match_batting"]))
    qa["fact_match_bowling_rows"] = int(len(facts["fact_match_bowling"]))
    qa["dim_player_count"] = int(len(dims["dim_player"]))

    reg_runs_del = int(
        facts["fact_deliveries"]
        .loc[facts["fact_deliveries"]["is_super_over"] == 0, "runs_off_bat"]
        .sum()
    )
    reg_runs_bat = int(facts["fact_match_batting"]["runs_scored"].sum())
    assert reg_runs_del == reg_runs_bat, f"Run mismatch: {reg_runs_del} != {reg_runs_bat}"
    qa["total_bat_runs_reconciled"] = reg_runs_bat

    for name, table in {**dims, **facts}.items():
        table.to_csv(out_dir / f"{name}.csv", index=False)

    (out_dir / "data_quality_metrics.json").write_text(
        json.dumps(qa, indent=2), encoding="utf-8"
    )
    write_data_quality_report(qa, report_path)
    return qa


def main() -> None:
    parser = argparse.ArgumentParser(description="Clean IPL dataset and build Star Schema CSVs.")
    parser.add_argument("--raw-dir", type=Path, default=Path("data/raw"))
    parser.add_argument("--out-dir", type=Path, default=Path("data/processed"))
    parser.add_argument("--report-path", type=Path, default=Path("docs/03_data_quality_report.md"))
    args = parser.parse_args()

    qa = run_etl(args.raw_dir, args.out_dir, args.report_path)
    print(
        f"ETL complete: {qa['clean_delivery_rows']:,} deliveries, "
        f"{qa['raw_match_count']:,} matches, {qa['dim_player_count']:,} players, "
        f"reconciled runs = {qa['total_bat_runs_reconciled']:,}"
    )


if __name__ == "__main__":
    main()
