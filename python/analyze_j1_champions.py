"""
J1 League (2020-2025) - Champions statistical profiling and normalization.

Note: Analytical logic and refactoring drafted with AI assistance and
manually verified for data hygiene, edge cases, and statistical metrics.
Non-commercial portfolio project using FotMob reference data.
"""

from __future__ import annotations

import difflib
from pathlib import Path
import pandas as pd

SEASONS = ["2020", "2021", "2022", "2023", "2024", "2025"]

CHAMPIONS = {
    "2020": "Kawasaki Frontale",
    "2021": "Kawasaki Frontale",
    "2022": "Yokohama F.Marinos",
    "2023": "Vissel Kobe",
    "2024": "Vissel Kobe",
    "2025": "Kashima Antlers",
}

SEASON_TOTAL_COLUMNS = {
    "Touches in opposition box",
    "Corners",
    "Big chances",
    "Big chances missed",
    "Set piece goals",
    "Set piece goals conceded",
    "Yellow cards",
    "Red cards",
    "Clean sheets",
}

# (category, direction: "higher" | "lower" | "neutral")
METRIC_SPECS: dict[str, tuple[str, str]] = {
    # Attack
    "Goals per match": ("Attack", "higher"),
    "Shots on target per match": ("Attack", "higher"),
    "Big chances": ("Attack", "higher"),
    "Touches in opposition box": ("Attack", "higher"),
    "Big chances missed": ("Attack", "neutral"),
    # Defence
    "Goals conceded per match": ("Defence", "lower"),
    "Clean sheets": ("Defence", "higher"),
    "Possession won final 3rd per match": ("Defence", "higher"),
    "Interceptions per match": ("Defence", "higher"),
    "Tackles per match": ("Defence", "higher"),
    "Clearances per match": ("Defence", "neutral"),
    "Saves per match": ("Defence", "neutral"),
    # Passing
    "Average possession": ("Passing", "higher"),
    "Accurate passes per match": ("Passing", "higher"),
    "Accurate long balls per match": ("Passing", "higher"),
    "Accurate crosses per match": ("Passing", "higher"),
    # Discipline
    "Fouls per match": ("Discipline", "neutral"),
    "Yellow cards": ("Discipline", "neutral"),
    "Red cards": ("Discipline", "neutral"),
    # Set pieces
    "Set piece goals": ("Set pieces", "higher"),
    "Set piece goals conceded": ("Set pieces", "lower"),
    "Corners": ("Set pieces", "higher"),
}


def matches_for_team_count(n_teams: int) -> int:
    if n_teams == 18:
        return 34
    if n_teams == 20:
        return 38
    raise ValueError(f"Unexpected team count for season: {n_teams}")


def load_and_normalize_season(season: str, data_dir: Path = Path(".")) -> pd.DataFrame:
    path = data_dir / f"jleague_clubs_{season}.csv"
    df = pd.read_csv(path, encoding="utf-8-sig")

    n_teams = len(df)
    matches = matches_for_team_count(n_teams)
    df["Season"] = season
    df["Season_matches"] = matches

    for col in df.columns:
        if col in ("Team", "Season"):
            continue
        cleaned = (
            df[col]
            .astype(str)
            .str.replace("%", "", regex=False)
            .str.strip()
        )
        df[col] = pd.to_numeric(cleaned, errors="coerce")

    for col in SEASON_TOTAL_COLUMNS:
        if col in df.columns:
            df[col] = df[col] / matches

    return df


def find_champion_row(sdf: pd.DataFrame, champ_name: str, season: str) -> pd.Series:
    teams = sdf["Team"].dropna().astype(str).tolist()
    norm_target = " ".join(champ_name.lower().split())

    exact_ci = sdf[sdf["Team"].astype(str).str.lower().str.strip() == norm_target]
    if not exact_ci.empty:
        return exact_ci.iloc[0]

    suggestions = difflib.get_close_matches(champ_name, teams, n=5, cutoff=0.4)
    raise ValueError(
        f"Champion '{champ_name}' not found in season {season}. "
        f"Close matches: {suggestions}. Available teams: {teams}"
    )


def build_champion_tables(
    data_dir: Path = Path("."),
    output_dir: Path | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    out_dir = output_dir if output_dir is not None else data_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    all_seasons = [load_and_normalize_season(s, data_dir) for s in SEASONS]
    league_df = pd.concat(all_seasons, ignore_index=True)

    detail_rows: list[dict] = []

    for season, champ_name in CHAMPIONS.items():
        sdf = league_df[league_df["Season"] == season].copy()
        champ_val_row = find_champion_row(sdf, champ_name, season)
        matched_team = str(champ_val_row["Team"])

        for metric, (category, direction) in METRIC_SPECS.items():
            if metric not in sdf.columns:
                continue

            series = sdf[metric].dropna()
            val = float(champ_val_row[metric])
            mean_val = float(series.mean())
            std_val = float(series.std(ddof=1))
            percentile = float((series <= val).mean() * 100.0)
            z_score = 0.0 if std_val == 0 else (val - mean_val) / std_val

            if direction == "higher":
                aligned_z = z_score
            elif direction == "lower":
                aligned_z = -z_score
            else:
                # Neutral discipline/volume metrics stay NA here and are zero-filled on SQL load.
                aligned_z = pd.NA

            detail_rows.append(
                {
                    "Season": season,
                    "Champion": matched_team,
                    "Category": category,
                    "Metric": metric,
                    "Direction": direction,
                    "Champion_value": val,
                    "League_mean": mean_val,
                    "Diff_vs_mean": val - mean_val,
                    "Percentile": percentile,
                    "Z_score": z_score,
                    "Aligned_z_score": aligned_z,
                }
            )

    metrics_long = pd.DataFrame(detail_rows)

    category_summary = (
        metrics_long.groupby(["Season", "Champion", "Category"], as_index=False)
        .agg(
            Directional_metrics_count=("Aligned_z_score", "count"),
            Category_aligned_z=("Aligned_z_score", "mean"),
            Avg_percentile=("Percentile", "mean"),
            Avg_raw_z=("Z_score", "mean"),
        )
    )

    metrics_long.to_csv(
        out_dir / "j1_champions_metrics_2020_2025.csv",
        index=False,
        encoding="utf-8-sig",
    )
    category_summary.to_csv(
        out_dir / "j1_champions_categories_2020_2025.csv",
        index=False,
        encoding="utf-8-sig",
    )

    return metrics_long, category_summary


if __name__ == "__main__":
    metrics_df, cat_df = build_champion_tables()
    print(
        "Saved: j1_champions_metrics_2020_2025.csv and "
        "j1_champions_categories_2020_2025.csv"
    )
    print(
        cat_df.pivot(
            index=["Season", "Champion"],
            columns="Category",
            values="Category_aligned_z",
        ).round(2)
    )
