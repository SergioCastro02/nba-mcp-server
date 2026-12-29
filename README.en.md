# NBA MCP Server

> 🇧🇷 [Ler em português](README.md) · This is the English version.

[![CI](https://github.com/SergioCastro02/nba-mcp-server/actions/workflows/ci.yml/badge.svg)](https://github.com/SergioCastro02/nba-mcp-server/actions/workflows/ci.yml)
[![Python](https://img.shields.io/badge/python-3.11%2B-blue)](pyproject.toml)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

A [Model Context Protocol](https://modelcontextprotocol.io) server that gives any
MCP-compatible LLM client (Claude Desktop, Cursor, VS Code, a custom LangGraph
agent) live access to NBA stats, standings, rosters, scores and box scores.

```
"Compare LeBron James and Kevin Durant's playoff scoring."
"Who led the league in assists in 2023-24?"
"What was the final score and top scorers of game 0042300405?"
```

The LLM answers these by calling tools on this server — no hard-coded data, no
scraping in the prompt.

---

## Why this project exists

Most "LLM + API" demos wire one API to one chatbot with glue code. MCP replaces the
glue with a protocol: write the server once, and every compatible client can use it.
This repo is a small, production-shaped example of that — caching, error handling,
a clean data/protocol split, tests, and two transports (stdio + HTTP).

## Tools

| Tool | What it does |
|------|--------------|
| `find_player(name)` | Resolve a player name → `player_id` |
| `find_team(name)` | Resolve a team name / city / abbreviation → `team_id` |
| `list_teams()` | All 30 teams with ids |
| `player_career_stats(player_id)` | Career + playoff averages + season-by-season |
| `league_standings(season)` | Standings by conference for a season |
| `team_roster(team_id, season)` | Roster with position, age, experience |
| `stat_leaders(season, stat, limit)` | Per-game leaders (points/rebounds/assists/…) |
| `scoreboard(game_date)` | Games and scores for a date (defaults to today) |
| `game_boxscore(game_id)` | Final score + top 5 scorers per side |

Every tool returns `{"ok": true, "data": ...}` or `{"ok": false, "error": "..."}` so
the model can recover from a bad name instead of hallucinating.

### Resources

| URI | Contents |
|-----|----------|
| `nba://teams` | The 30 teams with ids (JSON) |
| `nba://glossary` | What each stat field means (Markdown) |

### Prompts

| Prompt | Arguments |
|--------|-----------|
| `scouting_report` | `player_name`, `focus` (overall/offense/defense/playoffs) |
| `compare_players` | `player_a`, `player_b` |

Both walk the model through calling the tools and grounding every claim in the
returned numbers.

## Architecture

```mermaid
flowchart TD
    C["MCP client<br/>Claude Desktop / Cursor / nba-scout agent"] -->|"JSON-RPC: stdio or streamable HTTP"| S
    S["server.py<br/>tool schemas from docstrings + type hints,<br/>{ok, data | error} envelope"] --> N
    N["nba_client.py<br/>normalizes nba_api's 80-column rows<br/>into small LLM-friendly dicts"] --> K
    K["cache.py<br/>TTL disk cache: scores 5 min, season stats 6 h, rosters 30 d"] --> A
    A["nba_api"] --> W[("stats.nba.com")]
```

`nba_client.py` has no MCP dependency on purpose, so the same data layer can be
reused outside the protocol.

## Used by

[`nba-scout`](https://github.com/SergioCastro02/nba-scout), a multi-agent NBA
assistant (LangGraph + RAG), uses these tools for its stats agent. Point it at this
server with `NBA_SCOUT_MCP_SERVER_URL=http://localhost:8000/mcp`.

## Install

```bash
git clone https://github.com/SergioCastro02/nba-mcp-server
cd nba-mcp-server
python -m venv .venv && . .venv/Scripts/activate   # or source .venv/bin/activate
pip install -e ".[dev]"
```

## Run

```bash
nba-mcp-server                          # stdio (for Claude Desktop / Cursor)
nba-mcp-server --http                   # streamable HTTP on http://localhost:8000/mcp
nba-mcp-server --http --host 0.0.0.0    # bind all interfaces (containers)
```

`GET /healthz` returns `{"status": "ok"}` for load balancers and container probes.

### Claude Desktop

Add to `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "nba": {
      "command": "nba-mcp-server"
    }
  }
}
```

(Use the absolute path to the `.venv` binary if it isn't on your PATH.)

### MCP Inspector

```bash
npx @modelcontextprotocol/inspector nba-mcp-server
```

### End-to-end demo

Launches the server as a subprocess and drives it over stdio, exactly like a real
client would — resolves names to ids, compares two players' playoff stats, pulls
season leaders and a box score:

```bash
python examples/mcp_client_demo.py
```

## Deploy to AWS

Terraform stack for ECS Fargate + ALB + CloudWatch in [`infra/`](infra/README.md).

## Development

```bash
ruff check .
pytest
```

## Roadmap

- [x] `resources` for static reference data (`nba://teams`, `nba://glossary`)
- [x] `prompts` (`scouting_report`, `compare_players`)
- [x] IaC to deploy the HTTP transport to AWS ECS Fargate — see [`infra/`](infra/)
- [x] Continuous deployment workflow (GitHub OIDC -> ECR -> ECS, manual trigger) — see [`infra/`](infra/README.md)
- [ ] Stand up a public demo URL
- [ ] Publish to PyPI (packaging + trusted-publishing workflow ready — see [RELEASING.md](RELEASING.md))

This server is the tool layer for a larger project: a multi-agent NBA analysis
platform (LangGraph orchestration + RAG over news/recaps + AWS Bedrock).

## Data source & limits

Data comes from `stats.nba.com` via [`nba_api`](https://github.com/swar/nba_api).
It is unofficial and rate-limited; the disk cache absorbs most repeat calls.
Not affiliated with the NBA.

## License

MIT
