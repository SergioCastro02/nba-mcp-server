"""Data-layer tests. Static lookups run offline; normalization is tested with a fake
endpoint so we don't depend on stats.nba.com in CI."""

import pytest

from nba_mcp import cache, nba_client
from nba_mcp.nba_client import NbaError


@pytest.fixture(autouse=True)
def isolate_cache(monkeypatch, tmp_path):
    monkeypatch.setattr(cache, "_CACHE_DIR", tmp_path)


# --- static, offline -------------------------------------------------------- #
def test_find_player_known():
    result = nba_client.find_player("LeBron James")
    assert result["player_id"] == 2544
    assert result["name"] == "LeBron James"


def test_find_player_unknown_raises():
    with pytest.raises(NbaError):
        nba_client.find_player("Definitely Not A Player 9000")


def test_find_team_by_abbreviation():
    result = nba_client.find_team("BOS")
    assert result["team_id"] == 1610612738
    assert result["abbreviation"] == "BOS"


def test_list_teams_has_30():
    assert len(nba_client.list_teams()) == 30


# --- normalization with a fake endpoint ----------------------------------- #
class _FakeCareer:
    def __init__(self, *_, **__):
        pass

    def get_normalized_dict(self):
        return {
            "CareerTotalsRegularSeason": [
                {"GP": 100, "PTS": 2500, "REB": 500, "AST": 300,
                 "FG_PCT": 0.5, "FG3_PCT": 0.4, "FT_PCT": 0.9}
            ],
            "CareerTotalsPostSeason": [],
            "SeasonTotalsRegularSeason": [
                {"SEASON_ID": "2020-21", "TEAM_ABBREVIATION": "XXX", "GP": 50,
                 "PTS": 1000, "REB": 200, "AST": 150, "FG_PCT": 0.48}
            ],
        }


def test_player_career_stats_normalization(monkeypatch):
    monkeypatch.setattr(nba_client.playercareerstats, "PlayerCareerStats", _FakeCareer)
    out = nba_client.player_career_stats(1)
    assert out["regular_season_career"]["ppg"] == 25.0
    assert out["regular_season_career"]["games"] == 100
    assert out["playoffs_career"] is None
    assert out["seasons"][0]["season"] == "2020-21"
    assert out["seasons"][0]["ppg"] == 20.0


def test_stat_leaders_rejects_unknown_stat():
    with pytest.raises(NbaError):
        nba_client.stat_leaders("2023-24", "dunks", 5)
