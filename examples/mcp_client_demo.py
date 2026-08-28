"""End-to-end demo: launch the NBA MCP server as a subprocess and drive it over stdio,
exactly like Claude Desktop or a LangGraph agent would.

    python examples/mcp_client_demo.py
"""

from __future__ import annotations

import asyncio
import json
import sys

from mcp.client import Client
from mcp.client.stdio import StdioServerParameters

# Player names contain non-ASCII (Dončić, Jokić); make stdout cope on any console.
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")


async def main() -> None:
    # Launch the server the portable way: `python -m nba_mcp.server`.
    # In a real client config you'd point `command` at the `nba-mcp-server` binary.
    server = StdioServerParameters(command=sys.executable, args=["-m", "nba_mcp.server"])

    async with Client(server) as client:
        tools = await client.list_tools()
        print("Connected. Tools:", ", ".join(t.name for t in tools.tools), "\n")

        # 1. resolve two names -> ids
        curry = (await client.call_tool("find_player", {"name": "Stephen Curry"})).structured_content
        durant = (await client.call_tool("find_player", {"name": "Kevin Durant"})).structured_content
        print("find_player:", curry["data"]["name"], "/", durant["data"]["name"])

        # 2. pull career stats for each and compare
        for pid, label in [(curry["data"]["player_id"], "Curry"), (durant["data"]["player_id"], "Durant")]:
            stats = (await client.call_tool("player_career_stats", {"player_id": pid})).structured_content
            po = stats["data"]["playoffs_career"]
            print(f"  {label} playoffs: {po['ppg']} ppg, {po['rpg']} rpg, {po['apg']} apg on {po['fg3_pct']} 3P%")

        # 3. season leaders
        leaders = (await client.call_tool(
            "stat_leaders", {"season": "2023-24", "stat": "points", "limit": 3}
        )).structured_content
        print("\n2023-24 scoring leaders:")
        for row in leaders["data"]:
            print(f"  {row['rank']}. {row['player']} ({row['team']}) - {row['value']} ppg")

        # 4. a box score
        box = (await client.call_tool("game_boxscore", {"game_id": "0042300405"})).structured_content
        print("\n2024 Finals G5:", json.dumps(box["data"]["home"]["top_scorers"][0], indent=2))


if __name__ == "__main__":
    asyncio.run(main())
