"""
J1 League (2020-2025) - FotMob team stats scraper and seasonal CSV exporter.

Note: Pipeline structure drafted with AI assistance and manually verified
for data hygiene, edge cases, and schema mapping. Non-commercial portfolio
project using FotMob reference data (source HTML/JSON structure may change).
"""

from __future__ import annotations

import json
from pathlib import Path
import re
import sys
import time
import pandas as pd
import requests

BASE_URL = "https://www.fotmob.com/leagues/223/stats/j-league/teams"
DEFAULT_SEASONS = ["2020", "2021", "2022", "2023", "2024", "2025"]

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    ),
    "Accept": "application/json, text/plain, */*",
    "Accept-Language": "en-US,en;q=0.9",
    "Referer": "https://www.fotmob.com/",
    "Origin": "https://www.fotmob.com",
}

DROP_SUBSTRINGS = (
    "expected goals",
    "xg",
    "xgot",
    "fotmob rating",
    "rating_team",
    "attendance",
    "penalties",
    "squad value",
)

METRIC_ALIASES = {
    "possession": "Average possession",
    "average possession": "Average possession",
    "possession_percentage_team": "Average possession",
    "touches in opposition box": "Touches in opposition box",
    "touches in opp box": "Touches in opposition box",
    "shots": "Shots",
    "shots on target": "Shots on target",
    "shots on target per match": "Shots on target per match",
    "big chances": "Big chances",
    "big chances missed": "Big chances missed",
    "accurate passes": "Accurate passes",
    "accurate passes per match": "Accurate passes per match",
    "accurate passes %": "Accurate passes %",
    "pass accuracy": "Accurate passes %",
    "own half accurate passes": "Own half accurate passes",
    "opposition half accurate passes": "Opposition half accurate passes",
    "accurate long balls": "Accurate long balls",
    "accurate long balls per match": "Accurate long balls per match",
    "accurate long balls %": "Accurate long balls %",
    "long balls accurate": "Accurate long balls",
    "long balls accurate %": "Accurate long balls %",
    "accurate crosses": "Accurate crosses",
    "accurate crosses per match": "Accurate crosses per match",
    "accurate crosses %": "Accurate crosses %",
    "crosses accurate": "Accurate crosses",
    "crosses accurate %": "Accurate crosses %",
    "clearances": "Clearances",
    "clearances per match": "Clearances per match",
    "corners": "Corners",
    "interceptions": "Interceptions",
    "interceptions per match": "Interceptions per match",
    "possession won final 3rd per match": "Possession won final 3rd per match",
    "saves per match": "Saves per match",
    "set piece goals": "Set piece goals",
    "set piece goals conceded": "Set piece goals conceded",
    "successful tackles": "Successful tackles",
    "successful tackles %": "Successful tackles %",
    "tackles per match": "Tackles per match",
    "tackles won": "Successful tackles",
    "tackles won %": "Successful tackles %",
    "duels won": "Duels won",
    "duels won %": "Duels won %",
    "aerial duels won": "Aerial duels won",
    "aerial duels won %": "Aerial duels won %",
    "fouls committed": "Fouls committed",
    "fouls per match": "Fouls per match",
    "fouls": "Fouls committed",
    "yellow cards": "Yellow cards",
    "red cards": "Red cards",
    "clean sheets": "Clean sheets",
    "matches played": "Matches played",
    "matches": "Matches played",
    "goals scored": "Goals scored",
    "goals per match": "Goals per match",
    "goals": "Goals scored",
    "goals conceded": "Goals conceded",
    "goals conceded per match": "Goals conceded per match",
}

PREFERRED_ORDER = [
    "Team",
    "Matches played",
    "Goals scored",
    "Goals per match",
    "Goals conceded",
    "Goals conceded per match",
    "Average possession",
    "Possession won final 3rd per match",
    "Touches in opposition box",
    "Corners",
    "Shots",
    "Shots on target",
    "Shots on target per match",
    "Big chances",
    "Big chances missed",
    "Set piece goals",
    "Set piece goals conceded",
    "Accurate passes",
    "Accurate passes per match",
    "Accurate passes %",
    "Own half accurate passes",
    "Opposition half accurate passes",
    "Accurate long balls",
    "Accurate long balls per match",
    "Accurate long balls %",
    "Accurate crosses",
    "Accurate crosses per match",
    "Accurate crosses %",
    "Clearances",
    "Clearances per match",
    "Interceptions",
    "Interceptions per match",
    "Successful tackles",
    "Tackles per match",
    "Successful tackles %",
    "Duels won",
    "Duels won %",
    "Aerial duels won",
    "Aerial duels won %",
    "Fouls committed",
    "Fouls per match",
    "Yellow cards",
    "Red cards",
    "Clean sheets",
    "Saves per match",
]


def normalize_metric_name(raw_name: str) -> str:
    """Normalize metric title while preserving % suffix and mapping known aliases."""
    cleaned = re.sub(r"\s+", " ", str(raw_name)).strip()
    lowered = cleaned.lower()
    if lowered in METRIC_ALIASES:
        return METRIC_ALIASES[lowered]
    return cleaned


def is_dropped_metric(metric_name: str) -> bool:
    """Return True if metric matches any excluded metric name or pattern."""
    lowered = re.sub(r"\s+", " ", str(metric_name)).strip().lower()
    return any(token in lowered for token in DROP_SUBSTRINGS)


def extract_page_props(html: str) -> dict:
    """Extract pageProps from FotMob __NEXT_DATA__ script tag."""
    match = re.search(
        r'<script[^>]*\bid=["\']__NEXT_DATA__["\'][^>]*>(.*?)</script>',
        html,
        re.DOTALL,
    )
    if not match:
        raise RuntimeError("Could not find __NEXT_DATA__ script tag in HTML.")
    payload = json.loads(match.group(1))
    return payload.get("props", {}).get("pageProps", {})


def format_stat_value(raw_val, stat_obj: dict | None, metric_name: str):
    """Format values consistently (e.g. percentages with %)."""
    if raw_val is None or pd.isna(raw_val):
        return None
    if isinstance(stat_obj, dict):
        fmt = str(stat_obj.get("format") or "").lower()
        unit = str(stat_obj.get("unit") or stat_obj.get("suffix") or "")
        if ("%" in unit or "percent" in fmt) and not str(raw_val).endswith("%"):
            return f"{raw_val}%"
    if metric_name.endswith(" %") and not str(raw_val).endswith("%"):
        return f"{raw_val}%"
    return raw_val


def _collect_team_entries_from_payload(payload) -> list[dict]:
    """Recursively find dicts representing a team row with a value across FotMob schemas."""
    found: list[dict] = []

    if isinstance(payload, list):
        for item in payload:
            found.extend(_collect_team_entries_from_payload(item))
        return found

    if not isinstance(payload, dict):
        return found

    if isinstance(payload.get("StatList"), list):
        for stat_item in payload["StatList"]:
            if isinstance(stat_item, dict):
                team_name = (
                    stat_item.get("ParticipantName")
                    or stat_item.get("name")
                    or stat_item.get("teamName")
                )
                val = (
                    stat_item.get("StatValue")
                    if "StatValue" in stat_item
                    else stat_item.get("value")
                )
                if team_name is not None and val is not None:
                    found.append(
                        {
                            "name": team_name,
                            "value": val,
                            "stat": {
                                "name": payload.get("StatName"),
                                "title": payload.get("Title"),
                            },
                        }
                    )
        return found

    if isinstance(payload.get("TopLists"), list):
        for top_item in payload["TopLists"]:
            found.extend(_collect_team_entries_from_payload(top_item))
        return found

    if isinstance(payload.get("participant"), dict):
        p = dict(payload["participant"])
        if "value" not in p and "value" in payload:
            p["value"] = payload["value"]
        if "stat" not in p and isinstance(payload.get("stat"), dict):
            p["stat"] = payload["stat"]
        found.append(p)

    has_name = any(
        k in payload for k in ("name", "teamName", "participantName", "ParticipantName")
    )
    has_val = any(k in payload for k in ("value", "statValue", "StatValue"))
    if has_name and has_val and "fetchAllUrl" not in payload:
        found.append(payload)

    for key, val in payload.items():
        if key in ("teamColors", "stat", "style", "participant", "StatList", "TopLists"):
            continue
        if isinstance(val, (list, dict)):
            found.extend(_collect_team_entries_from_payload(val))

    return found


def _fetch_all_team_entries(session: requests.Session, fetch_url: str) -> list[dict]:
    """Fetch full team leaderboard from FotMob fetchAllUrl endpoint."""
    resp = session.get(fetch_url, headers=HEADERS, timeout=20)
    resp.raise_for_status()
    data = resp.json()
    return _collect_team_entries_from_payload(data)


def _extract_rows_from_stat_card(
    session: requests.Session,
    card: dict,
    stats_summary: dict,
) -> list[dict]:
    """Extract all team rows for a single FotMob stat card (preferring fetchAllUrl)."""
    stat_obj = card.get("stat") if isinstance(card.get("stat"), dict) else {}
    raw_metric = (
        card.get("header")
        or card.get("title")
        or stat_obj.get("title")
        or stat_obj.get("name")
    )
    if not raw_metric:
        return []

    metric_name = normalize_metric_name(raw_metric)
    if is_dropped_metric(metric_name):
        stats_summary["skipped_dropped_cards"] += 1
        return []

    entries: list[dict] = []
    fetch_url = card.get("fetchAllUrl")
    used_full = False

    if fetch_url:
        stats_summary["cards_with_fetch_all"] += 1
        try:
            entries = _fetch_all_team_entries(session, fetch_url)
            if entries:
                used_full = True
                stats_summary["full_endpoints_ok"] += 1
            else:
                stats_summary["full_endpoints_empty"] += 1
        except Exception as exc:
            stats_summary["full_endpoints_failed"] += 1
            stats_summary["errors"].append(f"{metric_name}: {exc}")

    if not entries:
        if isinstance(card.get("topThree"), list):
            entries.extend([x for x in card["topThree"] if isinstance(x, dict)])
        if isinstance(card.get("participant"), dict):
            entries.append(card["participant"])
        if entries and not used_full:
            stats_summary["fallback_cards"] += 1

    rows: list[dict] = []
    seen_teams: set[str] = set()

    for item in entries:
        team_name = (
            item.get("name")
            or item.get("teamName")
            or item.get("participantName")
            or item.get("ParticipantName")
        )
        raw_val = (
            item.get("value")
            if "value" in item
            else item.get("StatValue")
            if "StatValue" in item
            else item.get("statValue")
        )
        if not team_name or raw_val is None:
            continue

        team_str = str(team_name).strip()
        if team_str in seen_teams:
            continue
        seen_teams.add(team_str)

        item_stat = item.get("stat") if isinstance(item.get("stat"), dict) else stat_obj
        rows.append(
            {
                "Team": team_str,
                "metric": metric_name,
                "value": format_stat_value(raw_val, item_stat, metric_name),
            }
        )

    return rows


def build_teams_dataframe(page_props: dict, session: requests.Session) -> tuple[pd.DataFrame, dict]:
    """Convert all FotMob stats.teams cards into a wide team-by-metric DataFrame."""
    stats_section = page_props.get("stats") or {}
    teams_raw = stats_section.get("teams")

    if not teams_raw:
        raise RuntimeError(
            f"pageProps.stats.teams is empty. Available stats keys: {list(stats_section.keys())}"
        )

    cards = teams_raw if isinstance(teams_raw, list) else [teams_raw]
    stats_summary = {
        "total_cards": len(cards),
        "skipped_dropped_cards": 0,
        "cards_with_fetch_all": 0,
        "full_endpoints_ok": 0,
        "full_endpoints_empty": 0,
        "full_endpoints_failed": 0,
        "fallback_cards": 0,
        "errors": [],
    }

    records: list[dict] = []
    for card in cards:
        if isinstance(card, dict):
            records.extend(_extract_rows_from_stat_card(session, card, stats_summary))
            time.sleep(0.05)

    if not records:
        sample = cards[0] if cards else teams_raw
        raise RuntimeError(
            "Could not extract metrics from stats.teams. "
            f"Sample entry: {json.dumps(sample, ensure_ascii=False)[:600]}"
        )

    long_df = pd.DataFrame(records)
    wide_df = long_df.pivot_table(
        index="Team",
        columns="metric",
        values="value",
        aggfunc="first",
    ).reset_index()
    wide_df.columns.name = None

    cols_to_drop = [c for c in wide_df.columns if c != "Team" and is_dropped_metric(c)]
    wide_df = wide_df.drop(columns=cols_to_drop, errors="ignore")

    ordered_cols = [c for c in PREFERRED_ORDER if c in wide_df.columns]
    extra_cols = [c for c in wide_df.columns if c not in ordered_cols]
    wide_df = wide_df[ordered_cols + extra_cols]

    wide_df = wide_df.sort_values("Team").reset_index(drop=True)
    return wide_df, stats_summary


def export_season_csv(
    session: requests.Session,
    season: str,
    out_dir: Path = Path("."),
) -> Path:
    """Fetch a single J1 season page, extract team stats, and save jleague_clubs_<season>.csv."""
    url = f"{BASE_URL}?season={season}"
    response = session.get(url, headers=HEADERS, timeout=25)
    response.raise_for_status()

    page_props = extract_page_props(response.text)
    df, summary = build_teams_dataframe(page_props, session=session)

    out_dir.mkdir(parents=True, exist_ok=True)
    out_csv = out_dir / f"jleague_clubs_{season}.csv"
    df.to_csv(out_csv, index=False, encoding="utf-8-sig")

    print(
        f"[{season}] Saved {len(df)} teams x {len(df.columns)} cols -> {out_csv} "
        f"(full_ok={summary['full_endpoints_ok']}/{summary['cards_with_fetch_all']}, "
        f"fallback={summary['fallback_cards']}, failed={summary['full_endpoints_failed']})"
    )
    if summary["errors"]:
        print(f"[{season}] Endpoint warnings ({len(summary['errors'])}): {summary['errors'][:5]}")
    return out_csv


def main() -> None:
    seasons = sys.argv[1:] if len(sys.argv) > 1 else DEFAULT_SEASONS
    with requests.Session() as session:
        for idx, season in enumerate(seasons):
            try:
                export_season_csv(session=session, season=season)
            except Exception as exc:
                # Intentional per-season isolation so a single failed season does not abort the batch.
                print(f"[{season}] ERROR: {exc}")
            if idx < len(seasons) - 1:
                time.sleep(0.5)


if __name__ == "__main__":
    main()
