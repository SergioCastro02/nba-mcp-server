"""Server-level tests: tools are registered and the error envelope round-trips."""

from nba_mcp import nba_client
from nba_mcp.server import mcp

EXPECTED_TOOLS = {
    "find_player", "find_team", "list_teams", "player_career_stats",
    "league_standings", "team_roster", "stat_leaders", "scoreboard", "game_boxscore",
}


async def test_all_tools_registered():
    names = {t.name for t in await mcp.list_tools()}
    assert names == EXPECTED_TOOLS


async def test_tools_have_descriptions():
    for t in await mcp.list_tools():
        assert t.description, f"{t.name} is missing a docstring"


async def test_find_player_ok_envelope():
    result = await mcp.call_tool("find_player", {"name": "Nikola Jokic"})
    assert result.structured_content["ok"] is True
    assert result.structured_content["data"]["player_id"] == 203999


async def test_error_is_returned_not_raised(monkeypatch):
    def boom(_name):
        raise nba_client.NbaError("nope")

    monkeypatch.setattr(nba_client, "find_team", boom)
    result = await mcp.call_tool("find_team", {"name": "whatever"})
    assert result.structured_content == {"ok": False, "error": "nope"}
