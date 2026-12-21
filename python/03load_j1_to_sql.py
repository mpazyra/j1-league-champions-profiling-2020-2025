"""
J1 League (2020-2025) - Load normalized tables into SQL Server.

Note: Loader structure and refactoring drafted with AI assistance and
manually verified for data hygiene, null handling, and idempotent reloads.
Non-commercial portfolio project using FotMob reference data.
"""

from __future__ import annotations

import math
from pathlib import Path
import pandas as pd
import pyodbc

from analyze_j1_champions import METRIC_SPECS, SEASONS, build_champion_tables, load_and_normalize_season

SERVER = "."
DATABASE = "J1_Champions_2020_2025"


def get_connection() -> pyodbc.Connection:
    for driver in ("ODBC Driver 18 for SQL Server", "ODBC Driver 17 for SQL Server"):
        conn_str = (
            f"DRIVER={{{driver}}};"
            f"SERVER={SERVER};"
            f"DATABASE={DATABASE};"
            "Trusted_Connection=yes;"
            "TrustServerCertificate=yes;"
        )
        try:
            return pyodbc.connect(conn_str)
        except pyodbc.Error:
            continue
    raise RuntimeError("ODBC Driver 17 or 18 for SQL Server not found.")


def to_py_float(val: object, default: float = 0.0) -> float:
    if val is None or pd.isna(val):
        return default
    try:
        num = float(val)
    except (TypeError, ValueError):
        return default
    if math.isnan(num) or math.isinf(num):
        return default
    return num


def to_py_int(val: object, default: int = 0) -> int:
    if val is None or pd.isna(val):
        return default
    try:
        return int(val)
    except (TypeError, ValueError):
        return default


def build_league_long(
    data_dir: Path = Path("."),
    output_dir: Path | None = None,
) -> pd.DataFrame:
    out_dir = output_dir if output_dir is not None else data_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    rows: list[pd.DataFrame] = []
    for season in SEASONS:
        sdf = load_and_normalize_season(season, data_dir)
        cols = [m for m in METRIC_SPECS if m in sdf.columns]
        melted = sdf.melt(
            id_vars=["Season", "Team"],
            value_vars=cols,
            var_name="Metric",
            value_name="Team_value",
        )
        melted["Team_value"] = pd.to_numeric(melted["Team_value"], errors="coerce").fillna(0.0)
        rows.append(melted)

    league_long = pd.concat(rows, ignore_index=True)
    league_long.to_csv(
        out_dir / "j1_league_team_metrics_2020_2025.csv",
        index=False,
        encoding="utf-8-sig",
    )
    return league_long


def load_to_sql(metrics_df: pd.DataFrame, cat_df: pd.DataFrame, league_df: pd.DataFrame) -> None:
    conn = get_connection()
    cursor = conn.cursor()
    cursor.fast_executemany = True

    try:
        cursor.execute("TRUNCATE TABLE dbo.j1_champions_metrics;")
        cursor.execute("TRUNCATE TABLE dbo.j1_champions_categories;")
        cursor.execute("TRUNCATE TABLE dbo.j1_league_team_metrics;")

        metrics_rows = [
            (
                str(r.Season),
                str(r.Champion),
                str(r.Category),
                str(r.Metric),
                str(r.Direction),
                to_py_float(r.Champion_value),
                to_py_float(r.League_mean),
                to_py_float(r.Diff_vs_mean),
                to_py_float(r.Percentile),
                to_py_float(r.Z_score),
                # Intentional zero-fill for SQL load so downstream BI models stay NULL-free.
                to_py_float(r.Aligned_z_score),
            )
            for r in metrics_df.itertuples(index=False)
        ]
        cursor.executemany(
            """
            INSERT INTO dbo.j1_champions_metrics (
                Season, Champion, Category, Metric, Direction,
                Champion_value, League_mean, Diff_vs_mean, Percentile, Z_score, Aligned_z_score
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            metrics_rows,
        )

        cat_rows = [
            (
                str(r.Season),
                str(r.Champion),
                str(r.Category),
                to_py_int(r.Directional_metrics_count),
                to_py_float(r.Category_aligned_z),
                to_py_float(r.Avg_percentile),
                to_py_float(r.Avg_raw_z),
            )
            for r in cat_df.itertuples(index=False)
        ]
        cursor.executemany(
            """
            INSERT INTO dbo.j1_champions_categories (
                Season, Champion, Category, Directional_metrics_count,
                Category_aligned_z, Avg_percentile, Avg_raw_z
            ) VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            cat_rows,
        )

        league_rows = [
            (
                str(r.Season),
                str(r.Team),
                str(r.Metric),
                to_py_float(r.Team_value),
            )
            for r in league_df.itertuples(index=False)
        ]
        cursor.executemany(
            """
            INSERT INTO dbo.j1_league_team_metrics (Season, Team, Metric, Team_value)
            VALUES (?, ?, ?, ?)
            """,
            league_rows,
        )

        conn.commit()
        print(
            f"Loaded data (no NULLs): metrics={len(metrics_rows)}, "
            f"categories={len(cat_rows)}, league_teams={len(league_rows)}."
        )
    finally:
        cursor.close()
        conn.close()


if __name__ == "__main__":
    data_dir = Path(".")
    metrics_df, cat_df = build_champion_tables(data_dir=data_dir)
    league_df = build_league_long(data_dir=data_dir)
    load_to_sql(metrics_df, cat_df, league_df)
