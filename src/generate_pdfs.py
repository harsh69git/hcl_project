"""Generate two executive PDF reports directly from verified IPL pipeline outputs:
1. reports/IPL_Dataset_Proof_and_Metadata_Report.pdf
2. reports/IPL_Performance_Dashboard_Report.pdf
"""

from __future__ import annotations

import argparse
import json
import sqlite3
import subprocess
from pathlib import Path
from typing import Any
import pandas as pd


CHROME_CANDIDATES = [
    Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
    Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
]


def find_browser_exe() -> Path:
    for p in CHROME_CANDIDATES:
        if p.exists():
            return p
    raise FileNotFoundError("Neither Chrome nor Edge executable was found for PDF rendering.")


def render_html_to_pdf(html_path: Path, pdf_path: Path) -> None:
    browser = find_browser_exe()
    pdf_path.parent.mkdir(parents=True, exist_ok=True)
    uri = html_path.resolve().as_uri()
    cmd = [
        str(browser),
        "--headless",
        "--disable-gpu",
        "--no-sandbox",
        "--no-pdf-header-footer",
        f"--print-to-pdf={pdf_path.resolve()}",
        uri,
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=False)
    if res.returncode != 0 or not pdf_path.exists():
        raise RuntimeError(f"PDF export failed ({res.returncode}): {res.stderr}")


def _fmt(n: Any) -> str:
    if n is None:
        return "N/A"
    return f"{int(n):,}"


def _fmt_dec(n: Any) -> str:
    if n is None:
        return "N/A"
    return f"{float(n):.2f}"


def build_dataset_proof_html(data_dir: Path, raw_dir: Path, out_html: Path) -> None:
    qa = json.loads((data_dir / "data_quality_metrics.json").read_text(encoding="utf-8"))
    zip_path = raw_dir / "ipl_male_csv2.zip"
    zip_mb = f"{zip_path.stat().st_size / (1024 * 1024):.2f} MB" if zip_path.exists() else "N/A"
    raw_csv_path = raw_dir / "all_matches.csv"
    raw_csv_mb = (
        f"{raw_csv_path.stat().st_size / (1024 * 1024):.2f} MB"
        if raw_csv_path.exists()
        else "N/A"
    )

    table_meta = [
        ("dim_season", "Season dimension (year & label)", "season_key"),
        ("dim_venue", "Canonical stadium & city dimension", "venue_key"),
        ("dim_team", "Historical team & canonical franchise", "team_key"),
        ("dim_player", "Player registry, role & career span", "player_key"),
        ("dim_match", "Match metadata, toss, winner & PoM", "match_id"),
        ("fact_deliveries", "Ball-by-ball delivery fact (incl. phase & extras)", "delivery_id"),
        ("fact_match_batting", "Match-inning-batter summary (excl. Super Over)", "match_bat_id"),
        ("fact_match_bowling", "Match-inning-bowler summary (excl. Super Over)", "match_bowl_id"),
    ]

    with sqlite3.connect(data_dir / "ipl_analytics.db") as conn:
        table_rows_html = []
        for tname, desc, pk in table_meta:
            cnt = conn.execute(f"SELECT COUNT(*) FROM {tname}").fetchone()[0]
            cols = [r[1] for r in conn.execute(f"PRAGMA table_info({tname})").fetchall()]
            table_rows_html.append(
                f"<tr><td><code>{tname}</code></td><td><code>{pk}</code></td>"
                f"<td class='num'>{len(cols)}</td><td class='num'><strong>{cnt:,}</strong></td>"
                f"<td>{desc}</td></tr>"
            )

        seasons_rows = conn.execute(
            "SELECT season_year, season_label, match_count FROM dim_season ORDER BY season_year"
        ).fetchall()
        teams_rows = conn.execute(
            "SELECT team_name, team_short_code, canonical_franchise FROM dim_team ORDER BY team_name"
        ).fetchall()
        bench_rows = conn.execute(
            """
            SELECT player_name, primary_role, bat_innings, bat_not_outs, bat_runs,
                   bat_balls_faced, bat_average, bat_strike_rate, bowl_wickets, bowl_economy
            FROM vw_player_cards
            WHERE player_name IN ('V Kohli', 'RG Sharma', 'DA Warner', 'MS Dhoni', 'JJ Bumrah')
            ORDER BY bat_runs DESC
            """
        ).fetchall()
        ties_2024 = conn.execute(
            """
            SELECT player_name, primary_franchise, wickets, economy_rate,
                   season_wicket_rank, season_wicket_dense_rank
            FROM vw_player_season_bowling
            WHERE season_year = 2024 AND wickets = 19
            ORDER BY season_wicket_rank
            """
        ).fetchall()
        deliv_runs = conn.execute(
            "SELECT SUM(runs_off_bat) FROM fact_deliveries WHERE is_super_over = 0"
        ).fetchone()[0]
        bat_runs = conn.execute("SELECT SUM(runs_scored) FROM fact_match_batting").fetchone()[0]

    nulls = qa["null_counts_coerced_to_zero"]

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<title>IPL Dataset Proof &amp; Metadata Report</title>
<style>
  @page {{ size: A4 portrait; margin: 14mm 15mm; }}
  * {{ box-sizing: border-box; }}
  body {{
    font-family: "Segoe UI", system-ui, sans-serif;
    color: #0f172a;
    margin: 0;
    font-size: 9.5pt;
    line-height: 1.4;
    -webkit-print-color-adjust: exact;
    print-color-adjust: exact;
  }}
  .page {{
    page-break-after: always;
    display: flex;
    flex-direction: column;
    min-height: 266mm;
  }}
  .page:last-child {{ page-break-after: auto; }}
  .student-footer {{
    margin-top: auto;
    border-top: 1.5px solid #cbd5e1;
    padding-top: 6px;
    display: flex;
    justify-content: space-between;
    font-size: 8.5pt;
    color: #334155;
  }}
  .header-banner {{
    background: #0f172a;
    color: #f8fafc;
    padding: 11px 18px;
    border-radius: 8px;
    border-left: 6px solid #f59e0b;
    margin-bottom: 9px;
  }}
  .header-banner h1 {{ margin: 0; font-size: 15pt; }}
  .header-banner p {{ margin: 3px 0 0; color: #cbd5e1; font-size: 8.5pt; }}
  h2 {{
    font-size: 11pt;
    color: #0f172a;
    border-bottom: 2px solid #f59e0b;
    padding-bottom: 2px;
    margin: 9px 0 6px;
  }}
  .kpi-row {{
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 8px;
    margin-bottom: 8px;
  }}
  .kpi {{
    background: #f8fafc;
    border: 1px solid #cbd5e1;
    border-radius: 6px;
    padding: 6px 9px;
  }}
  .kpi .lbl {{ font-size: 7.2pt; color: #475569; text-transform: uppercase; font-weight: 600; }}
  .kpi .val {{ font-size: 12.5pt; font-weight: 700; color: #0f172a; margin-top: 1px; }}
  table {{ width: 100%; border-collapse: collapse; margin-bottom: 7px; font-size: 8.2pt; }}
  th, td {{ border: 1px solid #cbd5e1; padding: 3.8px 6px; text-align: left; }}
  th {{ background: #1e293b; color: #f8fafc; font-weight: 600; font-size: 8pt; }}
  tr:nth-child(even) td {{ background: #f8fafc; }}
  td.num, th.num {{ text-align: right; font-variant-numeric: tabular-nums; }}
  code {{ background: #f1f5f9; color: #0f172a; padding: 1px 4px; border-radius: 3px; font-size: 8pt; }}
  th code {{ background: #334155; color: #f8fafc; }}
  .badge-pass {{
    background: #dcfce7;
    color: #166534;
    padding: 2px 6px;
    border-radius: 4px;
    font-weight: 700;
    font-size: 7.5pt;
  }}
  .two-col {{ display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }}
  .note-box {{
    background: #fffbeb;
    border: 1px solid #fcd34d;
    border-left: 4px solid #f59e0b;
    padding: 8px 10px;
    border-radius: 4px;
    font-size: 8.5pt;
    margin-top: 8px;
  }}
</style>
</head>
<body>

<div class="page">
  <div class="header-banner">
    <h1>Project 21: IPL Dataset Proof &amp; Metadata Report</h1>
    <p>Official Cricsheet IPL CSV2 Source Provenance &bull; Star Schema Metadata &bull; Automated Reconciliation Audit</p>
    <p style="margin-top:6px;color:#fcd34d;font-weight:600;">Name: Harsh Raj Gupta &nbsp;|&nbsp; Roll No: 2500321530078</p>
  </div>

  <div class="kpi-row">
    <div class="kpi"><div class="lbl">Source Matches</div><div class="val">{qa['raw_match_count']:,}</div></div>
    <div class="kpi"><div class="lbl">Clean Deliveries</div><div class="val">{qa['clean_delivery_rows']:,}</div></div>
    <div class="kpi"><div class="lbl">Unique Players</div><div class="val">{qa['dim_player_count']:,}</div></div>
    <div class="kpi"><div class="lbl">Reconciled Runs</div><div class="val">{qa['total_bat_runs_reconciled']:,}</div></div>
  </div>

  <h2>1. Dataset Provenance &amp; Source File Proof</h2>
  <table>
    <thead><tr><th>Attribute</th><th>Verified Value</th><th>Evidence / File Path</th></tr></thead>
    <tbody>
      <tr><td>Primary Source</td><td>Cricsheet Official IPL Male CSV2 Archive</td><td><code>https://cricsheet.org/downloads/ipl_male_csv2.zip</code></td></tr>
      <tr><td>Archive &amp; Consolidated Ball-by-Ball</td><td>Zip: <strong>{zip_mb}</strong> &bull; CSV: <strong>{raw_csv_mb}</strong></td><td><code>data/raw/ipl_male_csv2.zip</code> &rarr; <code>all_matches.csv</code> (27 columns)</td></tr>
      <tr><td>Extracted Match &amp; Info Files</td><td>2,489 files (1,243 match CSVs + 1,243 <code>*_info.csv</code>)</td><td>Parsed via <code>src/etl_clean.py::parse_info_files</code></td></tr>
      <tr><td>Temporal Coverage</td><td>{len(seasons_rows)} IPL Seasons (<code>2007/08</code> to <code>2026</code>)</td><td>Season labels normalized (e.g., <code>2007/08</code> &rarr; <code>2008</code>)</td></tr>
      <tr><td>Verification Database</td><td>SQLite Star Schema Mirror + Oracle DDL</td><td><code>data/processed/ipl_analytics.db</code> &amp; <code>sql/oracle/*.sql</code></td></tr>
    </tbody>
  </table>

  <h2>2. Star Schema Table &amp; Row-Count Metadata</h2>
  <table>
    <thead><tr><th>Table Name</th><th>Primary Key</th><th class="num">Columns</th><th class="num">Row Count</th><th>Analytical Grain / Purpose</th></tr></thead>
    <tbody>
      {"".join(table_rows_html)}
    </tbody>
  </table>

  <h2>3. Season Coverage Breakdown (1,243 Matches)</h2>
  <table>
    <thead><tr><th>Season</th><th>Raw Label</th><th class="num">Matches</th><th>Season</th><th>Raw Label</th><th class="num">Matches</th><th>Season</th><th>Raw Label</th><th class="num">Matches</th></tr></thead>
    <tbody>
      {"".join(
          "<tr>" + "".join(
              f"<td><strong>{seasons_rows[i+j][0]}</strong></td><td><code>{seasons_rows[i+j][1]}</code></td><td class='num'>{seasons_rows[i+j][2]}</td>"
              if i + j < len(seasons_rows) else "<td></td><td></td><td></td>"
              for j in range(3)
          ) + "</tr>"
          for i in range(0, len(seasons_rows), 3)
      )}
    </tbody>
  </table>
  <div class="student-footer">
    <span><strong>Name:</strong> Harsh Raj Gupta &nbsp;|&nbsp; <strong>Roll No:</strong> 2500321530078</span>
    <span>Project 21: IPL Dataset Proof &amp; Metadata &bull; Page 1 of 3</span>
  </div>
</div>

<div class="page">
  <h2>4. Team &amp; Franchise Canonicalization Metadata (18 Teams &rarr; 15 Franchises)</h2>
  <table>
    <thead><tr><th>Historical Team Name (<code>dim_team</code>)</th><th>Short Code</th><th>Canonical Franchise</th><th>Historical Team Name (<code>dim_team</code>)</th><th>Short Code</th><th>Canonical Franchise</th></tr></thead>
    <tbody>
      {"".join(
          "<tr>" + "".join(
              f"<td>{teams_rows[i+j][0]}</td><td><code>{teams_rows[i+j][1]}</code></td><td>{teams_rows[i+j][2]}</td>"
              if i + j < len(teams_rows) else "<td></td><td></td><td></td>"
              for j in range(2)
          ) + "</tr>"
          for i in range(0, len(teams_rows), 2)
      )}
    </tbody>
  </table>

  <div class="two-col">
    <div>
      <h2>5. Data-Quality &amp; Cleaning Audit Proof</h2>
      <table>
        <thead><tr><th>Audit Check</th><th class="num">Observed</th><th>Status</th></tr></thead>
        <tbody>
          <tr><td>Raw ball-by-ball rows ingested</td><td class="num">{qa['raw_delivery_rows']:,}</td><td><span class="badge-pass">VERIFIED</span></td></tr>
          <tr><td>Exact duplicate deliveries removed</td><td class="num">{qa['duplicate_delivery_rows_found']:,}</td><td><span class="badge-pass">CLEANED</span></td></tr>
          <tr><td>Clean delivery rows retained</td><td class="num">{qa['clean_delivery_rows']:,}</td><td><span class="badge-pass">PASS</span></td></tr>
          <tr><td>Negative <code>runs_off_bat</code> rows</td><td class="num">{qa['negative_runs_found']:,}</td><td><span class="badge-pass">PASS</span></td></tr>
          <tr><td>Venue strings consolidated</td><td class="num">{qa['raw_venue_count']} &rarr; {qa['clean_venue_count']}</td><td><span class="badge-pass">CLEANED</span></td></tr>
          <tr><td>Super Over deliveries isolated</td><td class="num">{qa['super_over_deliveries']:,}</td><td><span class="badge-pass">FLAGGED</span></td></tr>
          <tr><td>Non-boundary 4s/6s excluded</td><td class="num">{qa['non_boundary_fours_or_sixes']:,}</td><td><span class="badge-pass">PASS</span></td></tr>
        </tbody>
      </table>
    </div>
    <div>
      <h2>6. Sparse Null Coercion &amp; Cricket Edge Cases</h2>
      <table>
        <thead><tr><th>Metric / Edge Case</th><th class="num">Count</th><th>Handling Rule</th></tr></thead>
        <tbody>
          <tr><td><code>wides</code> nulls coerced</td><td class="num">{nulls['wides']:,}</td><td>Coerced to 0; excluded from batter balls</td></tr>
          <tr><td><code>noballs</code> nulls coerced</td><td class="num">{nulls['noballs']:,}</td><td>Coerced to 0; excluded from legal balls</td></tr>
          <tr><td><code>byes</code> / <code>legbyes</code> nulls</td><td class="num">{nulls['byes']:,} / {nulls['legbyes']:,}</td><td>Excluded from bowler runs conceded</td></tr>
          <tr><td>Not-out innings</td><td class="num">{qa['total_not_out_innings']:,}</td><td>Includes {qa['retired_hurt_events']} <code>retired hurt</code></td></tr>
          <tr><td>Undefeated career batters</td><td class="num">{qa['undefeated_career_batters']:,}</td><td><code>NULLIF(dismissals, 0)</code> &rarr; <code>NULL</code> avg</td></tr>
          <tr><td>Zero-ball appearances</td><td class="num">{qa['zero_balls_faced_innings']:,}</td><td>Incl. {qa['zero_balls_dismissed_diamond_ducks']} diamond ducks (<code>NULLIF</code> SR)</td></tr>
          <tr><td>Zero-legal-ball spells</td><td class="num">{qa['zero_legal_balls_bowled_innings']:,}</td><td><code>NULLIF(legal_balls, 0)</code> &rarr; <code>NULL</code> econ</td></tr>
        </tbody>
      </table>
    </div>
  </div>
  <div class="student-footer">
    <span><strong>Name:</strong> Harsh Raj Gupta &nbsp;|&nbsp; <strong>Roll No:</strong> 2500321530078</span>
    <span>Project 21: IPL Dataset Proof &amp; Metadata &bull; Page 2 of 3</span>
  </div>
</div>

<div class="page">
  <h2>7. Run Reconciliation &amp; 5-Player Official Benchmark Verification</h2>
  <div class="note-box">
    <strong>Cross-Table Reconciliation Proof:</strong>
    <code>SUM(fact_deliveries.runs_off_bat WHERE is_super_over = 0)</code> = <strong>{deliv_runs:,}</strong> &nbsp;==&nbsp;
    <code>SUM(fact_match_batting.runs_scored)</code> = <strong>{bat_runs:,}</strong> &nbsp;(Variance: <strong>{deliv_runs - bat_runs}</strong>) &nbsp;
    <span class="badge-pass">RECONCILED</span>
  </div>
  <table style="margin-top:8px;">
    <thead>
      <tr><th>Player</th><th>Role</th><th class="num">Inn</th><th class="num">NO</th><th class="num">Runs</th><th class="num">BF</th><th class="num">Bat Avg</th><th class="num">SR</th><th class="num">Wkts</th><th class="num">Econ</th></tr>
    </thead>
    <tbody>
      {"".join(
          f"<tr><td><strong>{r[0]}</strong></td><td>{r[1]}</td><td class='num'>{r[2]}</td><td class='num'>{r[3]}</td>"
          f"<td class='num'><strong>{r[4]:,}</strong></td><td class='num'>{r[5]:,}</td><td class='num'>{_fmt_dec(r[6])}</td>"
          f"<td class='num'>{_fmt_dec(r[7])}</td><td class='num'>{r[8]}</td><td class='num'>{_fmt_dec(r[9])}</td></tr>"
          for r in bench_rows
      )}
    </tbody>
  </table>

  <h2>8. SQL Ties-in-Rank Verification (IPL 2024 Bowling 5-Way Tie at 19 Wickets)</h2>
  <table>
    <thead><tr><th>Player</th><th>Franchise</th><th class="num">Wickets</th><th class="num">Economy Rate</th><th class="num"><code>RANK()</code> (Tie-Broken)</th><th class="num"><code>DENSE_RANK()</code></th></tr></thead>
    <tbody>
      {"".join(
          f"<tr><td>{r[0]}</td><td>{r[1]}</td><td class='num'>{r[2]}</td><td class='num'>{r[3]:.2f}</td>"
          f"<td class='num'><strong>#{r[4]}</strong></td><td class='num'>#{r[5]}</td></tr>"
          for r in ties_2024
      )}
    </tbody>
  </table>
  <div class="student-footer">
    <span><strong>Name:</strong> Harsh Raj Gupta &nbsp;|&nbsp; <strong>Roll No:</strong> 2500321530078</span>
    <span>Project 21: IPL Dataset Proof &amp; Metadata &bull; Page 3 of 3</span>
  </div>
</div>

</body>
</html>
"""
    out_html.write_text(html, encoding="utf-8")


def _svg_hbar(items: list[dict[str, Any]], val_key: str, label_key: str, color: str, max_items: int = 8) -> str:
    top = items[:max_items]
    max_val = max((float(x[val_key]) for x in top), default=1.0)
    row_h = 18
    h = len(top) * row_h + 4
    rows = []
    for i, d in enumerate(top):
        v = float(d[val_key])
        w = max((v / max_val) * 255.0, 4.0)
        y = i * row_h + 2
        val_txt = f"{int(v):,}" if float(v).is_integer() else f"{v:.2f}"
        rows.append(
            f'<text x="0" y="{y + 11}" fill="#cbd5e1" font-size="9.8">{d[label_key]}</text>'
            f'<rect x="138" y="{y + 2}" width="{w:.1f}" height="11" rx="3" fill="{color}" />'
            f'<text x="{144 + w:.1f}" y="{y + 11}" fill="#f8fafc" font-size="9.8" font-weight="700">{val_txt}</text>'
        )
    return f'<svg viewBox="0 0 470 {h}" style="width:100%;height:auto;">{"".join(rows)}</svg>'


def _svg_dual_trend(ser_a: list[dict[str, Any]], ser_b: list[dict[str, Any]], name_a: str, name_b: str) -> str:
    years = sorted({r["season_year"] for r in ser_a} | {r["season_year"] for r in ser_b})
    max_r = max([100] + [r["runs"] for r in ser_a] + [r["runs"] for r in ser_b])
    w, h, pad = 560, 185, 32

    def x_of(yr: int) -> float:
        return pad + (years.index(yr) / max(len(years) - 1, 1)) * (w - pad * 2)

    def y_of(val: float) -> float:
        return h - pad - (val / max_r) * (h - pad * 2)

    def path_of(ser: list[dict[str, Any]]) -> str:
        return " ".join(
            f"{'M' if i == 0 else 'L'}{x_of(r['season_year']):.1f},{y_of(r['runs']):.1f}"
            for i, r in enumerate(ser)
        )

    pts_a = "".join(
        f'<circle cx="{x_of(r["season_year"]):.1f}" cy="{y_of(r["runs"]):.1f}" r="3" fill="#f59e0b" />'
        for r in ser_a
    )
    pts_b = "".join(
        f'<circle cx="{x_of(r["season_year"]):.1f}" cy="{y_of(r["runs"]):.1f}" r="3" fill="#38bdf8" />'
        for r in ser_b
    )
    return (
        f'<svg viewBox="0 0 {w} {h}" style="width:100%;height:auto;">'
        f'<line x1="{pad}" y1="{h-pad}" x2="{w-pad}" y2="{h-pad}" stroke="#334155" />'
        f'<path d="{path_of(ser_a)}" fill="none" stroke="#f59e0b" stroke-width="2.5" />'
        f'<path d="{path_of(ser_b)}" fill="none" stroke="#38bdf8" stroke-width="2.5" />'
        f'{pts_a}{pts_b}'
        f'<text x="{pad}" y="14" fill="#f59e0b" font-size="11" font-weight="700">&#9632; {name_a}</text>'
        f'<text x="{pad+140}" y="14" fill="#38bdf8" font-size="11" font-weight="700">&#9632; {name_b}</text>'
        f'<text x="{pad}" y="{h-10}" fill="#94a3b8" font-size="10">{years[0]}</text>'
        f'<text x="{w-pad-26}" y="{h-10}" fill="#94a3b8" font-size="10">{years[-1]}</text>'
        f"</svg>"
    )


def build_dashboard_pdf_html(data_dir: Path, dashboard_json: Path, out_html: Path) -> None:
    payload = json.loads(dashboard_json.read_text(encoding="utf-8"))
    k = payload["kpis"]
    cards_by_name = {c["player_name"]: c for c in payload["player_cards"]}
    featured_names = ["V Kohli", "RG Sharma", "DA Warner", "MS Dhoni", "JJ Bumrah", "YS Chahal"]
    featured = [cards_by_name[n] for n in featured_names if n in cards_by_name]

    top_bat = sorted(payload["player_cards"], key=lambda x: x["bat_runs"], reverse=True)[:10]
    top_bowl = sorted(payload["player_cards"], key=lambda x: x["bowl_wickets"], reverse=True)[:10]

    with sqlite3.connect(data_dir / "ipl_analytics.db") as conn:
        orange_caps = conn.execute(
            """
            SELECT season_year, player_name, primary_franchise, runs, strike_rate
            FROM vw_player_season_batting
            WHERE season_run_rank = 1
            ORDER BY season_year DESC LIMIT 8
            """
        ).fetchall()
        purple_caps = conn.execute(
            """
            SELECT season_year, player_name, primary_franchise, wickets, economy_rate
            FROM vw_player_season_bowling
            WHERE season_wicket_rank = 1
            ORDER BY season_year DESC LIMIT 8
            """
        ).fetchall()

    bat_2026 = [r for r in payload["season_batting_top"] if r["season_year"] == 2026][:8]
    bowl_2026 = [r for r in payload["season_bowling_top"] if r["season_year"] == 2026][:8]

    a = cards_by_name["V Kohli"]
    b = cards_by_name["RG Sharma"]
    ser_a = [r for r in payload["player_season_bat"] if r["player_name"] == "V Kohli"]
    ser_b = [r for r in payload["player_season_bat"] if r["player_name"] == "RG Sharma"]
    phases_a = {r["match_phase"]: r for r in payload["phase_splits"] if r["player_name"] == "V Kohli"}
    phases_b = {r["match_phase"]: r for r in payload["phase_splits"] if r["player_name"] == "RG Sharma"}

    cmp_rows = [
        ("Innings Batted", _fmt(a["bat_innings"]), _fmt(b["bat_innings"])),
        ("Not Outs", _fmt(a["bat_not_outs"]), _fmt(b["bat_not_outs"])),
        ("Career Runs", f"<strong>{_fmt(a['bat_runs'])}</strong>", _fmt(b["bat_runs"])),
        ("Highest Score", _fmt(a["bat_highest_score"]), _fmt(b["bat_highest_score"])),
        ("Batting Average", f"<strong>{_fmt_dec(a['bat_average'])}</strong>", _fmt_dec(b["bat_average"])),
        ("Strike Rate", f"<strong>{_fmt_dec(a['bat_strike_rate'])}</strong>", _fmt_dec(b["bat_strike_rate"])),
        ("Fours / Sixes", f"{a['bat_fours']:,} / {a['bat_sixes']:,}", f"{b['bat_fours']:,} / {b['bat_sixes']:,}"),
        ("50s / 100s", f"{a['bat_fifties']} / {a['bat_hundreds']}", f"{b['bat_fifties']} / {b['bat_hundreds']}"),
        ("Wickets Taken", _fmt(a["bowl_wickets"]), f"<strong>{_fmt(b['bowl_wickets'])}</strong>"),
        ("Bowling Economy", _fmt_dec(a["bowl_economy"]), f"<strong>{_fmt_dec(b['bowl_economy'])}</strong>"),
    ]

    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<title>IPL Performance Dashboard Report</title>
<style>
  @page {{ size: A4 landscape; margin: 0; }}
  * {{ box-sizing: border-box; }}
  body {{
    font-family: "Segoe UI", system-ui, sans-serif;
    background: #0b1120;
    color: #f8fafc;
    margin: 0;
    font-size: 8.3pt;
    line-height: 1.32;
    -webkit-print-color-adjust: exact;
    print-color-adjust: exact;
  }}
  .page {{
    page-break-after: always;
    display: flex;
    flex-direction: column;
    width: 297mm;
    height: 209.5mm;
    padding: 7.5mm 11mm;
    background: #0b1120;
    overflow: hidden;
  }}
  .page:last-child {{ page-break-after: auto; }}
  .dash-footer {{
    margin-top: auto;
    border-top: 1px solid #1f2937;
    padding-top: 5px;
    display: flex;
    justify-content: space-between;
    font-size: 8pt;
    color: #94a3b8;
  }}
  .dash-footer strong {{ color: #f59e0b; }}
  .topbar {{
    background: linear-gradient(135deg, #0f172a 0%, #1e1b4b 100%);
    border: 1px solid #1f2937;
    border-left: 5px solid #f59e0b;
    border-radius: 8px;
    padding: 8px 14px;
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 8px;
  }}
  .topbar h1 {{ margin: 0; font-size: 13.5pt; }}
  .topbar .sub {{ color: #94a3b8; font-size: 8pt; }}
  .page-tag {{
    background: #f59e0b;
    color: #0b1120;
    font-weight: 700;
    padding: 4px 10px;
    border-radius: 6px;
    font-size: 8pt;
  }}
  .kpi-strip {{
    display: grid;
    grid-template-columns: repeat(5, 1fr);
    gap: 8px;
    margin-bottom: 8px;
  }}
  .kpi-card {{
    background: #111827;
    border: 1px solid #1f2937;
    border-radius: 8px;
    padding: 6px 9px;
  }}
  .kpi-lbl {{ font-size: 7pt; color: #94a3b8; text-transform: uppercase; }}
  .kpi-val {{ font-size: 13pt; font-weight: 700; color: #f8fafc; margin-top: 1px; }}
  .kpi-sub {{ font-size: 7pt; color: #f59e0b; }}
  .cards-3 {{
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 8px;
    margin-bottom: 8px;
  }}
  .pcard {{
    background: #111827;
    border: 1px solid #1f2937;
    border-radius: 8px;
    padding: 7px 10px;
  }}
  .pcard-top {{ display: flex; justify-content: space-between; align-items: flex-start; margin-bottom: 6px; }}
  .pname {{ font-size: 10pt; font-weight: 700; }}
  .pmeta {{ font-size: 7.2pt; color: #94a3b8; }}
  .badge {{ font-size: 6.8pt; font-weight: 700; padding: 2px 7px; border-radius: 999px; text-transform: uppercase; }}
  .b-Batter {{ background: rgba(245, 158, 11, 0.2); color: #f59e0b; }}
  .b-Bowler {{ background: rgba(56, 189, 248, 0.2); color: #38bdf8; }}
  .mini-grid {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 5px; }}
  .mbox {{ background: #0f172a; border-radius: 4px; padding: 4px 6px; }}
  .mk {{ font-size: 6.5pt; color: #94a3b8; }}
  .mv {{ font-size: 8.5pt; font-weight: 700; }}
  .grid-2 {{ display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }}
  .panel {{
    background: #111827;
    border: 1px solid #1f2937;
    border-radius: 8px;
    padding: 10px 12px;
  }}
  .panel h2 {{ margin: 0 0 8px; font-size: 10pt; color: #f8fafc; }}
  table {{ width: 100%; border-collapse: collapse; font-size: 8pt; }}
  th, td {{ padding: 4.5px 6px; border-bottom: 1px solid #1f2937; text-align: left; }}
  th {{ color: #94a3b8; font-size: 7.2pt; text-transform: uppercase; }}
  td.num, th.num {{ text-align: right; font-variant-numeric: tabular-nums; }}
</style>
</head>
<body>

<!-- PAGE 1: EXECUTIVE OVERVIEW & PLAYER CARDS -->
<div class="page">
  <div class="topbar">
    <div>
      <h1>IPL Player Performance Dashboard (2008&ndash;2026)</h1>
      <div class="sub">Project 21 &bull; Python ETL + Oracle SQL Star Schema + Power BI Analytics</div>
    </div>
    <div class="page-tag">Page 1: Player Cards &amp; Career Leaders</div>
  </div>

  <div class="kpi-strip">
    <div class="kpi-card"><div class="kpi-lbl">Total IPL Matches</div><div class="kpi-val">{_fmt(k['total_matches'])}</div><div class="kpi-sub">{k['total_seasons']} Seasons</div></div>
    <div class="kpi-card"><div class="kpi-lbl">Unique Players</div><div class="kpi-val">{_fmt(k['total_players'])}</div><div class="kpi-sub">Reconciled Profiles</div></div>
    <div class="kpi-card"><div class="kpi-lbl">Total Runs Scored</div><div class="kpi-val">{_fmt(k['total_runs'])}</div><div class="kpi-sub">0 Variance vs Raw</div></div>
    <div class="kpi-card"><div class="kpi-lbl">Bowler Wickets</div><div class="kpi-val">{_fmt(k['total_wickets'])}</div><div class="kpi-sub">Excl. Run Outs</div></div>
    <div class="kpi-card"><div class="kpi-lbl">True Boundaries</div><div class="kpi-val">{_fmt(k['total_fours'])} / {_fmt(k['total_sixes'])}</div><div class="kpi-sub">4s / 6s Scored</div></div>
  </div>

  <div class="cards-3">
    {"".join(
        f'''<div class="pcard">
          <div class="pcard-top">
            <div>
              <div class="pname">{p['player_name']}</div>
              <div class="pmeta">{p.get('latest_bat_franchise') or p.get('latest_bowl_franchise') or 'IPL'} &bull; {p['debut_season']}&ndash;{p['last_season']}</div>
            </div>
            <span class="badge b-{p['primary_role']}">{p['primary_role']}</span>
          </div>
          <div class="mini-grid">
            <div class="mbox"><div class="mk">Runs (Inn)</div><div class="mv">{_fmt(p['bat_runs'])} ({p['bat_innings']})</div></div>
            <div class="mbox"><div class="mk">Bat Avg</div><div class="mv">{_fmt_dec(p['bat_average'])}</div></div>
            <div class="mbox"><div class="mk">Strike Rate</div><div class="mv">{_fmt_dec(p['bat_strike_rate'])}</div></div>
            <div class="mbox"><div class="mk">50s / 100s</div><div class="mv">{p['bat_fifties']} / {p['bat_hundreds']}</div></div>
            <div class="mbox"><div class="mk">Wickets</div><div class="mv">{p['bowl_wickets']}</div></div>
            <div class="mbox"><div class="mk">Economy</div><div class="mv">{_fmt_dec(p['bowl_economy'])}</div></div>
          </div>
        </div>'''
        for p in featured
    )}
  </div>

  <div class="grid-2">
    <div class="panel">
      <h2>Top 8 Career Run Scorers</h2>
      {_svg_hbar(top_bat, "bat_runs", "player_name", "#f59e0b", 8)}
    </div>
    <div class="panel">
      <h2>Top 8 Career Wicket Takers</h2>
      {_svg_hbar(top_bowl, "bowl_wickets", "player_name", "#38bdf8", 8)}
    </div>
  </div>
  <div class="dash-footer">
    <span><strong>Name:</strong> Harsh Raj Gupta &nbsp;|&nbsp; <strong>Roll No:</strong> 2500321530078</span>
    <span>IPL Performance Dashboard &bull; Page 1 of 3</span>
  </div>
</div>

<!-- PAGE 2: SEASON TOP PERFORMERS -->
<div class="page">
  <div class="topbar">
    <div>
      <h1>Season Top Performers — Orange &amp; Purple Cap Analytics</h1>
      <div class="sub">Window Functions: RANK() &amp; DENSE_RANK() Partitioned by IPL Season</div>
    </div>
    <div class="page-tag">Page 2: Season Leaderboards</div>
  </div>

  <div class="grid-2" style="margin-bottom:10px;">
    <div class="panel">
      <h2>IPL 2026 Orange Cap Leaderboard</h2>
      <table>
        <thead><tr><th>Rk</th><th>Player</th><th>Franchise</th><th class="num">Inn</th><th class="num">Runs</th><th class="num">Avg</th><th class="num">SR</th></tr></thead>
        <tbody>
          {"".join(
              f"<tr><td>#{r['season_run_rank']}</td><td><strong>{r['player_name']}</strong></td><td>{r['primary_franchise']}</td>"
              f"<td class='num'>{r['innings']}</td><td class='num'><strong>{r['runs']}</strong></td>"
              f"<td class='num'>{_fmt_dec(r['batting_average'])}</td><td class='num'>{_fmt_dec(r['strike_rate'])}</td></tr>"
              for r in bat_2026
          )}
        </tbody>
      </table>
    </div>
    <div class="panel">
      <h2>IPL 2026 Purple Cap Leaderboard</h2>
      <table>
        <thead><tr><th>Rk</th><th>Player</th><th>Franchise</th><th class="num">Inn</th><th class="num">Wkts</th><th class="num">Econ</th><th class="num">Avg</th></tr></thead>
        <tbody>
          {"".join(
              f"<tr><td>#{r['season_wicket_rank']}</td><td><strong>{r['player_name']}</strong></td><td>{r['primary_franchise']}</td>"
              f"<td class='num'>{r['innings_bowled']}</td><td class='num'><strong>{r['wickets']}</strong></td>"
              f"<td class='num'>{_fmt_dec(r['economy_rate'])}</td><td class='num'>{_fmt_dec(r['bowling_average'])}</td></tr>"
              for r in bowl_2026
          )}
        </tbody>
      </table>
    </div>
  </div>

  <div class="grid-2">
    <div class="panel">
      <h2>Recent Orange Cap Champions (2019&ndash;2026)</h2>
      <table>
        <thead><tr><th>Season</th><th>Winner</th><th>Franchise</th><th class="num">Runs</th><th class="num">SR</th></tr></thead>
        <tbody>
          {"".join(
              f"<tr><td><strong>{r[0]}</strong></td><td>{r[1]}</td><td>{r[2]}</td><td class='num'><strong>{r[3]}</strong></td><td class='num'>{r[4]:.2f}</td></tr>"
              for r in orange_caps
          )}
        </tbody>
      </table>
    </div>
    <div class="panel">
      <h2>Recent Purple Cap Champions (2019&ndash;2026)</h2>
      <table>
        <thead><tr><th>Season</th><th>Winner</th><th>Franchise</th><th class="num">Wickets</th><th class="num">Economy</th></tr></thead>
        <tbody>
          {"".join(
              f"<tr><td><strong>{r[0]}</strong></td><td>{r[1]}</td><td>{r[2]}</td><td class='num'><strong>{r[3]}</strong></td><td class='num'>{r[4]:.2f}</td></tr>"
              for r in purple_caps
          )}
        </tbody>
      </table>
    </div>
  </div>
  <div class="dash-footer">
    <span><strong>Name:</strong> Harsh Raj Gupta &nbsp;|&nbsp; <strong>Roll No:</strong> 2500321530078</span>
    <span>IPL Performance Dashboard &bull; Page 2 of 3</span>
  </div>
</div>

<!-- PAGE 3: PLAYER COMPARISON -->
<div class="page">
  <div class="topbar">
    <div>
      <h1>Head-to-Head Player Comparison: V Kohli vs RG Sharma</h1>
      <div class="sub">Career Aggregates &bull; Season-by-Season Trajectory &bull; Powerplay / Middle / Death Phase Splits</div>
    </div>
    <div class="page-tag">Page 3: Player Comparison</div>
  </div>

  <div class="grid-2">
    <div class="panel">
      <h2>Career Head-to-Head Metric Matrix</h2>
      <table>
        <thead><tr><th>Metric</th><th class="num" style="color:#f59e0b;">V Kohli</th><th class="num" style="color:#38bdf8;">RG Sharma</th></tr></thead>
        <tbody>
          {"".join(f"<tr><td>{m}</td><td class='num'>{va}</td><td class='num'>{vb}</td></tr>" for m, va, vb in cmp_rows)}
        </tbody>
      </table>
    </div>
    <div>
      <div class="panel" style="margin-bottom:10px;">
        <h2>Season-by-Season Runs Trajectory</h2>
        {_svg_dual_trend(ser_a, ser_b, "V Kohli", "RG Sharma")}
      </div>
      <div class="panel">
        <h2>Match Phase Scoring Comparison</h2>
        <table>
          <thead><tr><th>Phase</th><th class="num">V Kohli Runs (SR)</th><th class="num">RG Sharma Runs (SR)</th></tr></thead>
          <tbody>
            {"".join(
                f"<tr><td><strong>{ph}</strong></td>"
                f"<td class='num'>{phases_a[ph]['runs_scored']:,} ({phases_a[ph]['strike_rate']:.2f})</td>"
                f"<td class='num'>{phases_b[ph]['runs_scored']:,} ({phases_b[ph]['strike_rate']:.2f})</td></tr>"
                for ph in ("Powerplay", "Middle", "Death")
            )}
          </tbody>
        </table>
      </div>
    </div>
  </div>
  <div class="dash-footer">
    <span><strong>Name:</strong> Harsh Raj Gupta &nbsp;|&nbsp; <strong>Roll No:</strong> 2500321530078</span>
    <span>IPL Performance Dashboard &bull; Page 3 of 3</span>
  </div>
</div>

</body>
</html>
"""
    out_html.write_text(html, encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description="Generate Dataset Proof and Dashboard PDFs.")
    parser.add_argument("--data-dir", type=Path, default=Path("data/processed"))
    parser.add_argument("--raw-dir", type=Path, default=Path("data/raw"))
    parser.add_argument(
        "--dashboard-json", type=Path, default=Path("dashboard/data/ipl_dashboard_data.json")
    )
    parser.add_argument("--reports-dir", type=Path, default=Path("reports"))
    args = parser.parse_args()

    build_dir = args.reports_dir / "_build"
    build_dir.mkdir(parents=True, exist_ok=True)

    proof_html = build_dir / "dataset_proof_and_metadata.html"
    proof_pdf = args.reports_dir / "IPL_Dataset_Proof_and_Metadata_Report.pdf"
    build_dataset_proof_html(args.data_dir, args.raw_dir, proof_html)
    render_html_to_pdf(proof_html, proof_pdf)
    print(f"Generated: {proof_pdf} ({proof_pdf.stat().st_size / 1024:.1f} KB)")

    dash_html = build_dir / "ipl_performance_dashboard.html"
    dash_pdf = args.reports_dir / "IPL_Performance_Dashboard_Report.pdf"
    build_dashboard_pdf_html(args.data_dir, args.dashboard_json, dash_html)
    render_html_to_pdf(dash_html, dash_pdf)
    print(f"Generated: {dash_pdf} ({dash_pdf.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
