"""MCP server entrypoint.

Exposes the NBA data layer as Model Context Protocol tools. Each tool's docstring
and type hints become the JSON schema the LLM sees, so they are written for a model
to read, not just a human.

Run locally:
    nba-mcp-server                 # stdio transport (Claude Desktop, Cursor, ...)
    nba-mcp-server --http          # streamable HTTP on :8000
"""

from __future__ import annotations

import argparse
import datetime as _dt
import json
from typing import Any

from mcp.server.mcpserver import MCPServer
from starlette.requests import Request
from starlette.responses import JSONResponse

from . import __version__, nba_client
from .nba_client import NbaError

mcp = MCPServer(
    "nba",
    instructions=(
        "Tools for NBA stats, standings, rosters, scores and box scores. "
        "Resolve player/team names with find_player / find_team first to get an id, "
        "then pass that id to the other tools. Seasons are 'YYYY-YY', e.g. '2023-24'."
    ),
)


def _ok(data: Any) -> dict[str, Any]:
    return {"ok": True, "data": data}


def _err(message: str) -> dict[str, Any]:
    return {"ok": False, "error": message}


@mcp.tool()
def find_player(name: str) -> dict[str, Any]:
    """Look up an NBA player by full or partial name.

    Returns the player_id needed by player_career_stats, plus any other name matches.
    """
    try:
        return _ok(nba_client.find_player(name))
    except NbaError as e:
        return _err(str(e))


@mcp.tool()
def find_team(name: str) -> dict[str, Any]:
    """Look up an NBA team by name, city, or 3-letter abbreviation (e.g. 'BOS').

    Returns the team_id needed by team_roster.
    """
    try:
        return _ok(nba_client.find_team(name))
    except NbaError as e:
        return _err(str(e))


@mcp.tool()
def list_teams() -> dict[str, Any]:
    """List all 30 NBA teams with their ids and abbreviations."""
    return _ok(nba_client.list_teams())


@mcp.tool()
def player_career_stats(player_id: int) -> dict[str, Any]:
    """Career and per-season stats for a player.

    Get player_id from find_player. Returns regular-season and playoff career
    averages plus a season-by-season regular-season breakdown.
    """
    try:
        return _ok(nba_client.player_career_stats(player_id))
    except NbaError as e:
        return _err(str(e))


@mcp.tool()
def league_standings(season: str) -> dict[str, Any]:
    """Final or current standings for a season, split by conference.

    season is 'YYYY-YY', e.g. '2023-24'.
    """
    try:
        return _ok(nba_client.league_standings(season))
    except NbaError as e:
        return _err(str(e))


@mcp.tool()
def team_roster(team_id: int, season: str) -> dict[str, Any]:
    """Roster for a team in a given season.

    Get team_id from find_team. season is 'YYYY-YY'.
    """
    try:
        return _ok(nba_client.team_roster(team_id, season))
    except NbaError as e:
        return _err(str(e))


@mcp.tool()
def stat_leaders(season: str, stat: str = "points", limit: int = 10) -> dict[str, Any]:
    """Per-game statistical leaders for a season.

    stat is one of: points, rebounds, assists, steals, blocks, three_pointers.
    season is 'YYYY-YY'. limit is capped at 50.
    """
    try:
        return _ok(nba_client.stat_leaders(season, stat, min(limit, 50)))
    except NbaError as e:
        return _err(str(e))


@mcp.tool()
def scoreboard(game_date: str = "") -> dict[str, Any]:
    """Games and scores for a date (defaults to today).

    game_date is 'YYYY-MM-DD'.
    """
    date = game_date or _dt.datetime.now(tz=_dt.UTC).date().isoformat()
    try:
        return _ok({"date": date, "games": nba_client.scoreboard(date)})
    except NbaError as e:
        return _err(str(e))


@mcp.tool()
def game_boxscore(game_id: str) -> dict[str, Any]:
    """Box score summary for a game: final score and top 5 scorers per side.

    Get game_id from scoreboard.
    """
    try:
        return _ok(nba_client.game_boxscore(game_id))
    except NbaError as e:
        return _err(str(e))


# --------------------------------------------------------------------------- #
# Resources — data the model reads directly (no arguments, cacheable)          #
# --------------------------------------------------------------------------- #
@mcp.resource("nba://teams", mime_type="application/json")
def teams_resource() -> str:
    """The 30 NBA teams with ids and abbreviations."""
    return json.dumps(nba_client.list_teams(), indent=2)


@mcp.resource("nba://glossary", mime_type="text/markdown")
def glossary_resource() -> str:
    """What the stat fields returned by the tools mean."""
    return (
        "# Stat glossary\n\n"
        "- **ppg / rpg / apg** — points / rebounds / assists per game\n"
        "- **fg_pct** — field goal % (0-1)\n"
        "- **fg3_pct** — three-point % (0-1)\n"
        "- **ft_pct** — free throw % (0-1)\n"
        "- **games** — games played\n"
        "- **win_pct** — wins / (wins + losses)\n"
        "- **last_10** — record over the last 10 games\n"
        "- **season** — always `YYYY-YY`, e.g. `2023-24` is the 2023-24 season\n"
        "- **game_id** — NBA game id, from `scoreboard`; feed to `game_boxscore`\n"
    )


# --------------------------------------------------------------------------- #
# Prompts — reusable prompt templates a client can surface to the user        #
# --------------------------------------------------------------------------- #
@mcp.prompt()
def scouting_report(player_name: str, focus: str = "overall") -> str:
    """Build a scouting report for a player using the NBA tools.

    focus: 'overall', 'offense', 'defense', or 'playoffs'.
    """
    return (
        f"Write a concise scouting report on {player_name}, focused on their "
        f"{focus} profile.\n\n"
        "Steps:\n"
        f"1. Call find_player to resolve {player_name!r} to a player_id.\n"
        "2. Call player_career_stats with that id.\n"
        "3. Base every claim on the returned numbers. Compare regular-season vs "
        "playoff production and note the trend across recent seasons.\n"
        "4. Structure: one-line summary, strengths, weaknesses, trajectory. "
        "Cite the numbers you used."
    )


@mcp.prompt()
def compare_players(player_a: str, player_b: str) -> str:
    """Compare two players head-to-head using the NBA tools."""
    return (
        f"Compare {player_a} and {player_b}.\n\n"
        "1. find_player for each to get ids.\n"
        "2. player_career_stats for each.\n"
        "3. Produce a markdown table (career regular season + career playoffs) and "
        "a 2-3 sentence verdict on who has the stronger resume and why. "
        "Only use the returned numbers."
    )


@mcp.custom_route("/healthz", methods=["GET"])
async def healthz(_request: Request) -> JSONResponse:
    """Liveness probe for load balancers / container orchestrators."""
    return JSONResponse({"status": "ok", "version": __version__})


def main() -> None:
    parser = argparse.ArgumentParser(prog="nba-mcp-server", description=f"NBA MCP server {__version__}")
    parser.add_argument("--http", action="store_true", help="serve over streamable HTTP instead of stdio")
    parser.add_argument("--host", default="127.0.0.1", help="bind host for --http (use 0.0.0.0 in a container)")
    parser.add_argument("--port", type=int, default=8000, help="port for --http (default 8000)")
    args = parser.parse_args()

    if args.http:
        mcp.run(transport="streamable-http", host=args.host, port=args.port)
    else:
        mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
