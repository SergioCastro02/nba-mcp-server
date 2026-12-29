# Changelog

## Unreleased

- PyPI packaging metadata (classifiers, project URLs) and a trusted-publishing
  release workflow.

## 0.1.0

- 9 tools: `find_player`, `find_team`, `list_teams`, `player_career_stats`,
  `league_standings`, `team_roster`, `stat_leaders`, `scoreboard`, `game_boxscore`.
- Resources `nba://teams`, `nba://glossary`; prompts `scouting_report`,
  `compare_players`.
- stdio and streamable-HTTP transports, `/healthz`.
- TTL disk cache over `nba_api`.
- Dockerfile and Terraform for ECS Fargate.
