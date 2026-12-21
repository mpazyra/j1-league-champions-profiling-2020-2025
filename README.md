# J1 League Champions Profiling (2020–2025)

End-to-end football analytics & Business Intelligence project profiling J1 League champions across six seasons (2020–2025) using Python, SQL Server, and Power BI.

> **Personal & portfolio use only.** Independent sports analytics project; no raw source datasets are redistributed in this repository, and the project is not affiliated with, endorsed by, or licensed from third-party data providers.

## Overview

The project answers three core scouting and tactical questions:
1. **How do J1 League champions separate themselves from the league average?** (Aligned Z-scores across offensive, defensive, and set-piece metrics).
2. **Do all champions win in the same way?** (Season-by-season comparison across the project's tactical categories).
3. **What does the average champion profile look like?** (Per-match/per-90 benchmark cards and league comparison charts).

### Scope & Champions Covered
- **Seasons:** 2020–2025 (6 seasons; handling league-size transitions between 18 and 20 clubs / 34 and 38 matches).
- **Unique champions (4):** Kawasaki Frontale (2020, 2021), Yokohama F.Marinos (2022), Vissel Kobe (2023, 2024), Kashima Antlers (2025).
- **Metrics analyzed:** 22 team metrics grouped into 5 categories.

### Average J1 League Champion Benchmark (2020–2025)
- **Average possession:** 54.50%
- **Goals per match:** 1.95
- **Goals conceded per match:** 0.87
- **Big chances per match:** 2.75
- **Shots on target per match:** 5.25
- **Touches in opposition box per match:** 27.41
- **Tackles per match:** 14.00
- **Interceptions per match:** 11.62
- **Clearances per match:** 18.70
- **Possession won final 3rd per match:** 5.48
- **Fouls per match:** 10.27

## Repository Structure

- `python/export_j1_seasons.py`
- `python/analyze_j1_champions.py`
- `python/load_j1_to_sql.py`
- `sql/01_create_tables.sql`
- `sql/02_vw_j1_champions_league_comparison.sql`
- `slide_01_j1_overview.png`
- `slide_02_champions_overview.png`
- `slide_03_category_profiles.png`
- `slide_04_benchmark_vs_league.png`
- `README.md`

## Pipeline & Methodology

1. **Extraction (`python/export_j1_seasons.py`)**
   - Scrapes FotMob J1 League team stats for 2020–2025, normalizes metric names, excludes non-standard/restricted fields, and exports `jleague_clubs_<season>.csv`.
2. **Normalization & Profiling (`python/analyze_j1_champions.py`)**
   - Converts season totals to per-match rates using season match counts (34 vs. 38), computes Z-scores, direction-aligned Z-scores (`higher` / `lower` / `neutral`), percentiles, and category summaries.
3. **SQL Server Loading (`python/load_j1_to_sql.py`)**
   - Builds the long league table (`j1_league_team_metrics`) and performs idempotent `TRUNCATE` + `INSERT` loads into `J1_Champions_2020_2025` with explicit zero-filling for BI-ready tables.
4. **Database Schema & Analytical View (`sql/`)**
   - `01_create_tables.sql`: Creates `dbo.j1_champions_metrics`, `dbo.j1_champions_categories`, and `dbo.j1_league_team_metrics`.
   - `02_vw_j1_champions_league_comparison.sql`: Exposes `dbo.vw_j1_champions_league_comparison` with league rank, `Rank_label`, mean ratios, percentiles, and standardized Z-scores for Power BI.

## Report Slides

- **`slide_01_j1_overview.png` — Title & Scope KPIs:** Introduces the 2020–2025 study with headline counts (6 seasons, 22 metrics, 4 unique champions, 5 categories) and the title-winners timeline.

  ![J1 League Champions Overview](slide_01_j1_overview.png)

- **`slide_02_champions_overview.png` — Aligned Z-Score Strengths:** Compares champion deviations against the league average (average aligned Z-score `1.05`), highlighting attacking/final-third dominance and lower reliance on raw tackle volume.

  ![Champions Aligned Z-Score Overview](slide_02_champions_overview.png)

- **`slide_03_category_profiles.png` — Champion Archetypes (2020–2025):** Contrasts title-winning styles via radar/matrix profiles and KPI callouts—from Kawasaki Frontale's attacking peaks (2020 overall `1.66`) and Vissel Kobe's balance (2024) to Kashima Antlers' less dominant statistical profile (2025 overall `0.29`).

  ![Category Profiles](slide_03_category_profiles.png)

- **`slide_04_benchmark_vs_league.png` — Average Champion Benchmark:** Summarizes the mean champion profile (`54.50%` possession, `1.95` goals/match, `0.87` conceded/match, `2.75` big chances/match, `5.25` shots on target/match, `27.41` box touches/match, `14.00` tackles/match, `11.62` interceptions/match, `18.70` clearances/match, `5.48` final-third recoveries/match, `10.27` fouls/match) against league averages.

  ![Benchmark vs League](slide_04_benchmark_vs_league.png)

## Data Attribution & Notes

- **Source & Usage:** Reference match/season statistics come from FotMob for non-commercial portfolio and analytical demonstration purposes; scraper selectors may require updates if upstream schemas change.
- **AI Assistance & Verification:** Code and SQL schemas were drafted with AI assistance and manually verified for edge cases, normalization logic, and reporting accuracy.
