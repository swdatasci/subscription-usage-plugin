# /// script
# requires-python = ">=3.10"
# dependencies = ["mcp==1.30.0"]
# ///
"""Local stdio MCP entrypoint; launch with uv run --script server.py."""
from typing import Literal
from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations
from usage import get_usage

mcp = FastMCP("Subscription Usage")


@mcp.tool(annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False,
                                     idempotentHint=True, openWorldHint=True))
def get_subscription_usage(provider: Literal["all", "codex", "claude", "ollama"] = "all") -> dict:
    """Get subscription quota percentages used, remaining, and UTC reset times.

    Reads existing local subscription credentials. Makes no inference requests.
    Results cache for 60 seconds per process. Missing weekly quota is null,
    never zero; Ollama monthly plans are labeled monthly.
    """
    return get_usage(provider)


if __name__ == "__main__":
    mcp.run(transport="stdio")
