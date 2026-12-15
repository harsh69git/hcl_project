"""Load processed Star Schema CSVs into an Oracle Database using python-oracledb."""

from __future__ import annotations

import argparse
import csv
from pathlib import Path
from typing import Any
import oracledb


LOAD_ORDER = [
    "dim_season",
    "dim_venue",
    "dim_team",
    "dim_player",
    "dim_match",
    "fact_deliveries",
    "fact_match_batting",
    "fact_match_bowling",
]


def _coerce_cell(val: str) -> Any:
    if val == "" or val is None:
        return None
    return val


def load_csv_to_table(
    conn: oracledb.Connection, table_name: str, csv_path: Path, batch_size: int = 5000
) -> int:
    """Batch-insert CSV rows into an Oracle table using executemany."""
    with csv_path.open("r", encoding="utf-8", newline="") as f:
        reader = csv.reader(f)
        headers = next(reader)
        placeholders = ", ".join(f":{i + 1}" for i in range(len(headers)))
        cols = ", ".join(headers)
        sql = f"INSERT INTO {table_name} ({cols}) VALUES ({placeholders})"

        cursor = conn.cursor()
        batch: list[list[Any]] = []
        total = 0
        for row in reader:
            batch.append([_coerce_cell(c) for c in row])
            if len(batch) >= batch_size:
                cursor.executemany(sql, batch)
                total += len(batch)
                batch.clear()
        if batch:
            cursor.executemany(sql, batch)
            total += len(batch)
        conn.commit()
        cursor.close()
    return total


def main() -> None:
    parser = argparse.ArgumentParser(description="Load Star Schema CSVs into Oracle DB.")
    parser.add_argument("--user", required=True, help="Oracle username")
    parser.add_argument("--password", required=True, help="Oracle password")
    parser.add_argument("--dsn", required=True, help="Oracle DSN, e.g. localhost:1521/XEPDB1")
    parser.add_argument("--data-dir", type=Path, default=Path("data/processed"))
    args = parser.parse_args()

    with oracledb.connect(user=args.user, password=args.password, dsn=args.dsn) as conn:
        for table in LOAD_ORDER:
            csv_file = args.data_dir / f"{table}.csv"
            count = load_csv_to_table(conn, table, csv_file)
            print(f"Loaded {count:,} rows into {table.upper()}")


if __name__ == "__main__":
    main()
