"""FastMCP tools for Datacircle's open API (https://api.datacircle.dev/v1): find the best GTM APIs, no key.

add_datacircle_tools(mcp) adds the four to a FastMCP server beside its own; datacircle_tools() gives them as Tools;
each is an async function by its name. fastmcp_datacircle.server is a server of its own on stdio. See
https://datacircle.dev.
"""

from fastmcp_datacircle._api import DatacircleError
from fastmcp_datacircle.tools import (
    add_datacircle_tools,
    datacircle_best_plans,
    datacircle_list_apis,
    datacircle_provider,
    datacircle_search_plans,
    datacircle_tools,
)

__version__ = "0.1.1"
__all__ = [
    "DatacircleError",
    "add_datacircle_tools",
    "datacircle_best_plans",
    "datacircle_list_apis",
    "datacircle_provider",
    "datacircle_search_plans",
    "datacircle_tools",
]
