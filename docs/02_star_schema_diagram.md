# Star Schema & Entity-Relationship Architecture

## 1. Star Schema Overview

The IPL Analytics Warehouse uses a **dimensional star schema** optimized for both **Oracle SQL** analytical queries and **Power BI** import/DirectQuery star-schema relationships (1-to-many single-direction filters from dimensions to facts).

- **Granular Delivery Fact (`FACT_DELIVERIES`)**: Ball-by-ball grain (`match_id`, `inning`, `over_num`, `ball_in_over`, `delivery_seq`). Powers phase analysis (Powerplay 1–6, Middle 7–15, Death 16–20), dot-ball %, and custom dynamic splits.
- **Pre-Aggregated Match-Player Facts (`FACT_MATCH_BATTING`, `FACT_MATCH_BOWLING`)**: Match-inning-player grain for fast player cards, 50s/100s, 4W/5W hauls, not-out tracking, and Power BI card rendering without scanning 260k+ ball rows on every visual.
- **Conformed Dimensions**: `DIM_SEASON`, `DIM_TEAM`, `DIM_PLAYER`, `DIM_VENUE`, `DIM_MATCH`.

## 2. Mermaid Entity-Relationship Diagram

```mermaid
erDiagram
    DIM_SEASON ||--o{ DIM_MATCH : "hosts"
    DIM_VENUE ||--o{ DIM_MATCH : "played_at"
    DIM_TEAM ||--o{ DIM_MATCH : "team1 / team2 / winner"

    DIM_MATCH ||--o{ FACT_DELIVERIES : "contains"
    DIM_TEAM ||--o{ FACT_DELIVERIES : "batting_team / bowling_team"
    DIM_PLAYER ||--o{ FACT_DELIVERIES : "striker / non_striker / bowler / dismissed"

    DIM_MATCH ||--o{ FACT_MATCH_BATTING : "summarizes"
    DIM_SEASON ||--o{ FACT_MATCH_BATTING : "season"
    DIM_TEAM ||--o{ FACT_MATCH_BATTING : "batting_team"
    DIM_PLAYER ||--o{ FACT_MATCH_BATTING : "batter"

    DIM_MATCH ||--o{ FACT_MATCH_BOWLING : "summarizes"
    DIM_SEASON ||--o{ FACT_MATCH_BOWLING : "season"
    DIM_TEAM ||--o{ FACT_MATCH_BOWLING : "bowling_team"
    DIM_PLAYER ||--o{ FACT_MATCH_BOWLING : "bowler"

    DIM_SEASON {
        NUMBER season_key PK
        VARCHAR2 season_label UK
        NUMBER season_year
        NUMBER match_count
    }

    DIM_VENUE {
        NUMBER venue_key PK
        VARCHAR2 venue_name UK
        VARCHAR2 city
    }

    DIM_TEAM {
        NUMBER team_key PK
        VARCHAR2 team_name UK
        VARCHAR2 team_short_code
        VARCHAR2 canonical_franchise
    }

    DIM_PLAYER {
        NUMBER player_key PK
        VARCHAR2 player_name UK
        VARCHAR2 primary_role
        NUMBER debut_season
        NUMBER last_season
    }

    DIM_MATCH {
        NUMBER match_id PK
        NUMBER season_key FK
        NUMBER venue_key FK
        DATE match_date
        NUMBER team1_key FK
        NUMBER team2_key FK
        NUMBER toss_winner_key FK
        VARCHAR2 toss_decision
        NUMBER winner_key FK
        VARCHAR2 result_type
        NUMBER win_margin
        VARCHAR2 player_of_match
        NUMBER is_no_result
    }

    FACT_DELIVERIES {
        NUMBER delivery_id PK
        NUMBER match_id FK
        NUMBER season_key FK
        NUMBER inning
        NUMBER over_num
        NUMBER ball_in_over
        VARCHAR2 match_phase
        NUMBER batting_team_key FK
        NUMBER bowling_team_key FK
        NUMBER striker_key FK
        NUMBER non_striker_key FK
        NUMBER bowler_key FK
        NUMBER runs_off_bat
        NUMBER extras
        NUMBER wides
        NUMBER noballs
        NUMBER byes
        NUMBER legbyes
        NUMBER penalty
        NUMBER is_legal_ball
        NUMBER is_batter_ball
        NUMBER is_bowler_wicket
        VARCHAR2 wicket_type
        NUMBER dismissed_player_key FK
    }

    FACT_MATCH_BATTING {
        NUMBER match_bat_id PK
        NUMBER match_id FK
        NUMBER season_key FK
        NUMBER inning
        NUMBER batting_team_key FK
        NUMBER bowling_team_key FK
        NUMBER player_key FK
        NUMBER batting_position
        NUMBER runs_scored
        NUMBER balls_faced
        NUMBER fours
        NUMBER sixes
        NUMBER dot_balls
        NUMBER is_not_out
        NUMBER is_fifty
        NUMBER is_hundred
    }

    FACT_MATCH_BOWLING {
        NUMBER match_bowl_id PK
        NUMBER match_id FK
        NUMBER season_key FK
        NUMBER inning
        NUMBER bowling_team_key FK
        NUMBER batting_team_key FK
        NUMBER player_key FK
        NUMBER legal_balls
        NUMBER runs_conceded
        NUMBER wickets_taken
        NUMBER dot_balls_bowled
        NUMBER wides_conceded
        NUMBER noballs_conceded
        NUMBER is_four_wickets
        NUMBER is_five_wickets
    }
```

## 3. Design Decisions & Rationale

1. **Dual Fact Grain**: Power BI visuals for Player Cards and Season Leaderboards query `FACT_MATCH_BATTING` / `FACT_MATCH_BOWLING` (~25k–35k rows each), giving sub-second slicer response, while Phase Splits (Powerplay/Middle/Death) query `FACT_DELIVERIES` (~260k+ rows).
2. **Franchise Canonicalization**: `DIM_TEAM` retains both `team_name` (season-accurate historical name) and `canonical_franchise` (e.g., mapping *Delhi Daredevils* -> *Delhi Capitals*, *Kings XI Punjab* -> *Punjab Kings*, *Royal Challengers Bangalore* -> *Royal Challengers Bengaluru*) so analysts can slice either by historical match team or unified franchise.
3. **Surrogate Integer Keys**: All dimension joins in Oracle SQL and Power BI use numeric keys (`season_key`, `team_key`, `player_key`, `venue_key`) for faster B-Tree indexing and smaller VertiPaq dictionary memory.
4. **Super Over Separation**: `FACT_DELIVERIES.inning > 2` flags Super Over balls (`is_super_over = 1`), excluded from `FACT_MATCH_BATTING` and `FACT_MATCH_BOWLING` to match official IPL career statistics.
