# /// script
# requires-python = ">=3.10"
# dependencies = ["mcp==1.30.0"]
# ///
"""Local stdio MCP entrypoint; launch with uv run --script server.py."""
from typing import Any, Literal
from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations
from usage import get_usage

mcp = FastMCP("Subscription Usage")


@mcp.tool(annotations=ToolAnnotations(readOnlyHint=True, destructiveHint=False,
                                     idempotentHint=True, openWorldHint=True))
def get_subscription_usage(provider: Literal["all", "codex", "claude", "ollama"] = "all",
                           include_advice: bool | None = None,
                           backend: Literal["direct", "ai-usagebar"] | None = None) -> dict[str, Any]:
    """Get subscription quota percentages used, remaining, and UTC reset times.

    Direct mode reads local subscription credentials. ai-usagebar mode delegates
    to the installed CLI and its configured accounts/cache. No inference requests.
    backend overrides SUB_USAGE_BACKEND (default direct).
    Results cache for 60 seconds per process. Missing weekly quota is null,
    never zero; Ollama monthly plans are labeled monthly.
    include_advice overrides the SUB_USAGE_ADVICE environment default (on).
    Set false for percentages only, true for usage-pace advice, null for default.
    """
    return get_usage(provider, include_advice, backend)


if __name__ == "__main__":
    mcp.run(transport="stdio")
