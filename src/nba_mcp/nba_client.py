"""Data layer: wraps `nba_api`, applies caching, and normalizes responses.

Everything the MCP tools return flows through here. Keeping it separate means the
same client can later feed a RAG pipeline or a LangGraph agent without touching MCP.

Design rules for the normalized output:
- small dicts, snake-free human field names an LLM can reason about
- numbers stay numbers; percentages are 0-1 floats rounded to 3 places
- never dump the raw 80-column nba_api rows
"""

from __future__ import annotations

from typing import Any

from nba_api.stats.endpoints import (
    boxscoretraditionalv3,
    commonteamroster,
    leaguedashplayerstats,
    leaguestandingsv3,
    playercareerstats,
    scoreboardv3,
)
from nba_api.stats.static import players as static_players
from nba_api.stats.static import teams as static_teams

from .cache import cached

# stats.nba.com is slow; these TTLs balance freshness vs. speed.
_TTL_STATIC = 30 * 24 * 3600   # rosters change slowly within a season
_TTL_SEASON = 6 * 3600         # season aggregates
_TTL_SCORES = 5 * 60           # live-ish scores
_TIMEOUT = 30


class NbaError(RuntimeError):
    """Raised when a lookup fails in a way worth showing the user."""


def _pct(value: Any) -> float | None:
    try:
        return round(float(value), 3)
    except (TypeError, ValueError):
        return None


# --------------------------------------------------------------------------- #
# Static lookups (bundled with nba_api, no network)                            #
# --------------------------------------------------------------------------- #
def find_player(name: str) -> dict[str, Any]:
    matches = static_players.find_players_by_full_name(name)
    if not matches:
        raise NbaError(f"No player found matching {name!r}.")
    p = matches[0]
    return {
        "player_id": p["id"],
        "name": p["full_name"],
        "is_active": p["is_active"],
        "other_matches": [m["full_name"] for m in matches[1:5]],
    }


def find_team(name: str) -> dict[str, Any]:
    matches = static_teams.find_teams_by_full_name(name) or [
        t for t in static_teams.get_teams() if name.upper() == t["abbreviation"]
    ]
    if not matches:
        raise NbaError(f"No team found matching {name!r}.")
    t = matches[0]
    return {
        "team_id": t["id"],
        "name": t["full_name"],
        "abbreviation": t["abbreviation"],
        "city": t["city"],
        "year_founded": t["year_founded"],
    }


def list_teams() -> list[dict[str, Any]]:
    return [
        {"team_id": t["id"], "name": t["full_name"], "abbreviation": t["abbreviation"]}
        for t in sorted(static_teams.get_teams(), key=lambda t: t["full_name"])
    ]


# --------------------------------------------------------------------------- #
# Networked endpoints                                                          #
# --------------------------------------------------------------------------- #
def player_career_stats(player_id: int) -> dict[str, Any]:
    def _fetch() -> dict[str, Any]:
        data = playercareerstats.PlayerCareerStats(
            player_id=player_id, timeout=_TIMEOUT
        ).get_normalized_dict()

        def totals(key: str) -> dict[str, Any] | None:
            rows = data.get(key) or []
            if not rows:
                return None
            r = rows[0]
            gp = r["GP"] or 1
            return {
                "games": r["GP"],
                "ppg": round((r["PTS"] or 0) / gp, 1),
                "rpg": round((r["REB"] or 0) / gp, 1),
                "apg": round((r["AST"] or 0) / gp, 1),
                "fg_pct": _pct(r["FG_PCT"]),
                "fg3_pct": _pct(r["FG3_PCT"]),
                "ft_pct": _pct(r["FT_PCT"]),
                "total_points": r["PTS"],
            }

        seasons = [
            {
                "season": s["SEASON_ID"],
                "team": s["TEAM_ABBREVIATION"],
                "games": s["GP"],
                "ppg": round((s["PTS"] or 0) / (s["GP"] or 1), 1),
                "rpg": round((s["REB"] or 0) / (s["GP"] or 1), 1),
                "apg": round((s["AST"] or 0) / (s["GP"] or 1), 1),
                "fg_pct": _pct(s["FG_PCT"]),
            }
            for s in data.get("SeasonTotalsRegularSeason", [])
        ]
        return {
            "regular_season_career": totals("CareerTotalsRegularSeason"),
            "playoffs_career": totals("CareerTotalsPostSeason"),
            "seasons": seasons,
        }

    return cached("career", {"player_id": player_id}, _TTL_SEASON, _fetch)


def league_standings(season: str) -> dict[str, list[dict[str, Any]]]:
    def _fetch() -> dict[str, list[dict[str, Any]]]:
        rows = leaguestandingsv3.LeagueStandingsV3(
            season=season, timeout=_TIMEOUT
        ).get_normalized_dict()["Standings"]
        out: dict[str, list[dict[str, Any]]] = {"East": [], "West": []}
        for r in rows:
            out[r["Conference"]].append(
                {
                    "rank": r["PlayoffRank"],
                    "team": f"{r['TeamCity']} {r['TeamName']}",
                    "wins": r["WINS"],
                    "losses": r["LOSSES"],
                    "win_pct": _pct(r["WinPCT"]),
                    "last_10": r["L10"],
                    "streak": r["strCurrentStreak"],
                }
            )
        for teams_in_conf in out.values():
            teams_in_conf.sort(key=lambda x: x["rank"])
        return out

    return cached("standings", {"season": season}, _TTL_SEASON, _fetch)


def team_roster(team_id: int, season: str) -> list[dict[str, Any]]:
    def _fetch() -> list[dict[str, Any]]:
        rows = commonteamroster.CommonTeamRoster(
            team_id=team_id, season=season, timeout=_TIMEOUT
        ).get_normalized_dict()["CommonTeamRoster"]
        return [
            {
                "player_id": r["PLAYER_ID"],
                "name": r["PLAYER"],
                "number": r["NUM"],
                "position": r["POSITION"],
                "height": r["HEIGHT"],
                "age": r["AGE"],
                "experience": r["EXP"],
            }
            for r in rows
        ]

    return cached("roster", {"team_id": team_id, "season": season}, _TTL_STATIC, _fetch)


def stat_leaders(season: str, stat: str, limit: int) -> list[dict[str, Any]]:
    field = {
        "points": "PTS",
        "rebounds": "REB",
        "assists": "AST",
        "steals": "STL",
        "blocks": "BLK",
        "three_pointers": "FG3M",
    }.get(stat)
    if field is None:
        raise NbaError(f"Unknown stat {stat!r}. Use one of: points, rebounds, assists, steals, blocks, three_pointers.")

    def _fetch() -> list[dict[str, Any]]:
        rows = leaguedashplayerstats.LeagueDashPlayerStats(
            season=season, per_mode_detailed="PerGame", timeout=_TIMEOUT
        ).get_normalized_dict()["LeagueDashPlayerStats"]
        rows.sort(key=lambda r: r.get(field) or 0, reverse=True)
        return [
            {
                "rank": i + 1,
                "player": r["PLAYER_NAME"],
                "team": r["TEAM_ABBREVIATION"],
                "games": r["GP"],
                "value": round(r[field] or 0, 1),
                "ppg": round(r["PTS"] or 0, 1),
                "rpg": round(r["REB"] or 0, 1),
                "apg": round(r["AST"] or 0, 1),
            }
            for i, r in enumerate(rows[:limit])
        ]

    return cached(
        "leaders", {"season": season, "stat": stat, "limit": limit}, _TTL_SEASON, _fetch
    )


def scoreboard(game_date: str) -> list[dict[str, Any]]:
    def _fetch() -> list[dict[str, Any]]:
        games = scoreboardv3.ScoreboardV3(
            game_date=game_date, timeout=_TIMEOUT
        ).get_dict()["scoreboard"]["games"]
        return [
            {
                "game_id": g["gameId"],
                "status": g["gameStatusText"],
                "home": g["homeTeam"]["teamTricode"],
                "home_score": g["homeTeam"].get("score"),
                "away": g["awayTeam"]["teamTricode"],
                "away_score": g["awayTeam"].get("score"),
                "series": g.get("seriesText") or None,
            }
            for g in games
        ]

    return cached("scoreboard", {"game_date": game_date}, _TTL_SCORES, _fetch)


def game_boxscore(game_id: str) -> dict[str, Any]:
    def _fetch() -> dict[str, Any]:
        box = boxscoretraditionalv3.BoxScoreTraditionalV3(
            game_id=game_id, timeout=_TIMEOUT
        ).get_dict()["boxScoreTraditional"]

        def side(team: dict[str, Any]) -> dict[str, Any]:
            leaders = sorted(
                team["players"],
                key=lambda p: p["statistics"].get("points", 0),
                reverse=True,
            )[:5]
            return {
                "team": team["teamTricode"],
                "points": team["statistics"].get("points"),
                "top_scorers": [
                    {
                        "player": f"{p['firstName']} {p['familyName']}",
                        "points": p["statistics"].get("points"),
                        "rebounds": p["statistics"].get("reboundsTotal"),
                        "assists": p["statistics"].get("assists"),
                        "minutes": p["statistics"].get("minutes"),
                    }
                    for p in leaders
                ],
            }

        return {
            "game_id": box["gameId"],
            "home": side(box["homeTeam"]),
            "away": side(box["awayTeam"]),
        }

    return cached("boxscore", {"game_id": game_id}, _TTL_SCORES, _fetch)
