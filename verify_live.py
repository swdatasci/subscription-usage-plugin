# /// script
# requires-python = ">=3.10"
# dependencies = ["mcp==1.30.0"]
# ///
"""Run with uv run --script verify_live.py [optional installed plugin path]."""
import asyncio
import datetime as dt
import json
import os
from pathlib import Path
import sys
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client


async def main():
    plugin = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent / "plugins/subscription-usage"
    config = json.loads((plugin / "mcp.json").read_text())["mcpServers"]["subscription-usage"]
    overlay = json.loads((plugin / ".mcp.json").read_text())["mcpServers"]["subscription-usage"]
    # Match Codex's portable configuration plus its supported env_vars overlay.
    env = {key: os.environ[key] for key in overlay["env_vars"] if key in os.environ}
    params = StdioServerParameters(command=config["command"],
        args=[arg.replace("${PLUGIN_ROOT}", str(plugin.resolve())) for arg in config["args"]], env=env)
    async with stdio_client(params) as (read, write):
        async with ClientSession(read, write) as client:
            await client.initialize()
            listing = await client.list_tools()
            tool = next(t for t in listing.tools if t.name == "get_subscription_usage")
            assert tool.annotations.readOnlyHint is True
            response = await client.call_tool(tool.name, {"provider": "all"})
            assert not response.isError, response
            data = response.structuredContent
            if data is None:
                data = json.loads(response.content[0].text)
            rows = data["providers"]
            assert {r["provider"] for r in rows} == {"codex", "claude", "ollama"}
            for row in rows:
                assert row["status"] in ("ok", "no_weekly_quota"), row
                for w in row["windows"]:
                    assert 0 <= w["used_percent"] <= 100
                    assert abs(w["used_percent"] + w["remaining_percent"] - 100) < .001
                    if w["resets_at"]:
                        assert dt.datetime.fromisoformat(w["resets_at"]).tzinfo is not None
                if row["status"] == "ok":
                    weekly = next(w for w in row["windows"] if w["period"] == "weekly")
                    assert row["weekly_used_percent"] == weekly["used_percent"]
                print(row["provider"], row["status"], row["weekly_used_percent"])
            again = await client.call_tool(tool.name, {"provider": "all"})
            assert again.structuredContent == response.structuredContent
            invalid = await client.call_tool(tool.name, {"provider": "invalid"})
            assert invalid.isError
            off = (await client.call_tool(tool.name, {"include_advice": False})).structuredContent
            on = (await client.call_tool(tool.name, {"include_advice": True})).structuredContent
            off_again = (await client.call_tool(tool.name, {"include_advice": False})).structuredContent
            assert off["advice_enabled"] is False and on["advice_enabled"] is True
            assert all("advice" not in r for r in off["providers"])
            assert all("advice" in r for r in on["providers"])
            assert off == off_again
            assert off["providers"] == [{k: v for k, v in r.items() if k != "advice"} for r in on["providers"]]
            print("PASS: advice on/off/on isolation and cached usage preservation")
            print("PASS: MCP startup, discovery, live reads, percentages, resets, cache, input validation")


asyncio.run(main())
