# Insights Summary — IPL Player Performance Dashboard (2008–2026)

All metrics below are computed directly from the reconciled Star Schema (`1,243` matches, `295,729` clean deliveries, `808` unique players, `381,233` regular-innings batter runs).

---

## 1. Five-Player Benchmark Verification

To satisfy the acceptance criteria, career statistics for **5 benchmark IPL players** were computed from ball-by-ball deliveries using official cricket laws (excluding Super Overs from standard totals, excluding wides from batter balls faced, and keeping `retired hurt` as not-out):

| Player | Role | Bat Inn | Not Outs | Runs | Balls Faced | Bat Avg | Strike Rate | 50s / 100s | Bowl Inn | Wickets | Economy |
| :--- | :--- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **V Kohli** | Batter | 275 | 44 | **9,336** | 6,926 | 40.42 | 134.80 | 68 / 9 | 26 | 4 | 8.80 |
| **RG Sharma** | Batter | 276 | 31 | **7,329** | 5,514 | 29.91 | 132.92 | 49 / 2 | 32 | 15 | 8.02 |
| **DA Warner** | Batter | 184 | 22 | **6,565** | 4,697 | 40.52 | 139.77 | 62 / 4 | 1 | 0 | 12.00 |
| **MS Dhoni** | Batter | 242 | **100** | **5,439** | 3,957 | 38.30 | 137.45 | 24 / 0 | 0 | 0 | N/A |
| **JJ Bumrah** | Bowler | 33 | 25 | 75 | 86 | 9.38 | 87.21 | 0 / 0 | 158 | **187** | **7.34** |

Key verification takeaways:
- **Not-Out Impact (`MS Dhoni`)**: MS Dhoni finished **100** of his 242 innings unbeaten (`41.3%` not-out rate), lifting his batting average from `22.48` (runs/innings) to the true cricket average of **`38.30`** (`5,439 / 142`).
- **Missing / Non-Bowling Guard (`MS Dhoni`)**: With `0` bowling innings, `NULLIF(legal_balls / 6.0, 0)` cleanly yields `N/A` (`NULL`) instead of division-by-zero errors.

---

## 2. All-Time Career Leaders

### Top 5 Run Scorers
1. **V Kohli** — 9,336 runs (Avg 40.42, SR 134.80, 9 centuries, 68 fifties)
2. **RG Sharma** — 7,329 runs (Avg 29.91, SR 132.92, 2 centuries, 49 fifties)
3. **S Dhawan** — 6,769 runs (Avg 35.26, SR 127.14, 2 centuries, 51 fifties)
4. **DA Warner** — 6,565 runs (Avg 40.52, SR 139.77, 4 centuries, 62 fifties)
5. **KL Rahul** — 5,815 runs (Avg 46.15, SR 139.15, 6 centuries, 45 fifties)

### Top 5 Wicket Takers
1. **YS Chahal** — 233 wickets (Econ 8.05, Avg 23.25, SR 17.33)
2. **B Kumar** — 226 wickets (Econ 7.71, Avg 26.16, SR 20.35)
3. **SP Narine** — 207 wickets (Econ **6.79**, Avg 25.42, SR 22.47)
4. **PP Chawla** — 192 wickets (Econ 7.96, Avg 26.60, SR 20.05)
5. **JJ Bumrah** — 187 wickets (Econ 7.34, Avg 23.75, SR 19.42)

---

## 3. Recent Season Champions & Tie-Breaking Insights

- **Recent Orange Cap Winners**:
  - **2026**: V Suryavanshi (Rajasthan Royals) — 776 runs at SR **237.31**
  - **2025**: B Sai Sudharsan (Gujarat Titans) — 759 runs at SR 156.17
  - **2024**: V Kohli (Royal Challengers Bengaluru) — 741 runs at SR 154.70
  - **2023**: Shubman Gill (Gujarat Titans) — 890 runs at SR 157.80
- **Recent Purple Cap Winners**:
  - **2026**: K Rabada (Gujarat Titans) — 29 wickets (Econ 9.68)
  - **2025**: M Prasidh Krishna (Gujarat Titans) — 25 wickets (Econ 8.27)
  - **2024**: HV Patel (Punjab Kings) — 24 wickets (Econ 9.73)
- **Ties in Rank Demonstrated (2024 Bowling)**: Five bowlers (`T Natarajan`, `Harshit Rana`, `Avesh Khan`, `Arshdeep Singh`, `AD Russell`) tied at **19 wickets** in IPL 2024. Using Oracle SQL `DENSE_RANK()` assigns all five to rank `#4`, while `RANK() OVER (ORDER BY wickets DESC, economy_rate ASC)` breaks the tie deterministically (`#4` through `#8`) by economy rate (`9.06` to `10.06`).
