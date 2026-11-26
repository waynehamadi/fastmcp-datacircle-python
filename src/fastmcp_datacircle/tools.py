"""Four FastMCP tools on Datacircle's open API, https://api.datacircle.dev/v1: no key, no account.

Each is an async function, one call of the API, made a FastMCP Tool by Tool.from_function: add_datacircle_tools(mcp)
adds the four to a server beside its own tools, datacircle_tools() gives them unbound. A client sees each tool's name,
its description and its parameters (their descriptions and bounds in the schema). Each makes one HTTPS GET and gives
the model the API's answer as JSON. A refusal (an unknown slug, a number out of range, the API out of reach) is a
DatacircleError, a ToolError, whose words FastMCP sends the client as the tool's error, so the model can call again.
"""

from typing import Annotated, Any, Literal, Optional

from fastmcp.tools import Tool
from pydantic import Field

from fastmcp_datacircle import _api

try:
    from mcp_types import ToolAnnotations
except ImportError:  # fastmcp 2, on the mcp SDK 1
    from mcp.types import ToolAnnotations

Limit = Annotated[Optional[int], Field(ge=1, le=50, description="How many plans to give, 1 to 50. null for 10.")]


async def datacircle_list_apis(
    query: Annotated[Optional[str], Field(description="Words of the API's name or slug, like 'email' or 'linkedin profile': the APIs that hold the most of them come first. null for the sheet's order.")] = None,
    limit: Annotated[Optional[int], Field(ge=1, le=200, description="How many APIs to give, 1 to 200. null for 20.")] = None,
) -> dict[str, Any]:
    """Lists the GTM APIs on Datacircle's sheet (https://datacircle.dev), with each API's slug, how many plans and providers it has and its best plan. Use it first to find an API's slug. Gives total, the APIs found, and apis, up to limit of them."""
    return await _api.get(_api.list_apis(query, limit))


async def datacircle_best_plans(
    slug: Annotated[str, Field(description="The API's slug, like 'email-finder' or 'linkedin-profile'. datacircle_list_apis gives every slug.")],
    limit: Limit = None,
) -> dict[str, Any]:
    """Gives an API's plans best first by their score out of 100 on Datacircle's benchmark (https://datacircle.dev), each with its rank, provider, plan, $ per 1,000 calls and its page: the best providers of an API. perThousand is a plan's price of 1,000 items in dollars, pay the plan's whole price in its currency."""
    return await _api.get(_api.best_plans(slug, limit))


async def datacircle_search_plans(
    api: Annotated[Optional[str], Field(description="Only this API's plans: its name or slug, like 'email-finder'. A provider's name goes in query, never here. null for every API.")] = None,
    query: Annotated[Optional[str], Field(description="Words that must all appear in the provider's or plan's name, like 'bright data'. null for every plan.")] = None,
    sort: Annotated[Optional[Literal["score", "provider", "price"]], Field(description="score (best first), provider (A to Z) or price ($ per 1,000, lowest first). null for score.")] = None,
    limit: Limit = None,
    offset: Annotated[Optional[int], Field(ge=0, description="How many found plans to skip first. null for 0.")] = None,
) -> dict[str, Any]:
    """Searches every plan on Datacircle's sheet (https://datacircle.dev), or one API's, by provider or plan name, sorted by score, provider or price. Gives total, offset and up to limit plans. perThousand is a plan's price of 1,000 items in dollars, pay the plan's whole price in its currency."""
    return await _api.get(_api.search_plans(api, query, sort, limit, offset))


async def datacircle_provider(
    slug: Annotated[str, Field(description="The provider's slug, like 'bright-data', or its name, like 'Bright Data': the name is made a slug.")],
) -> dict[str, Any]:
    """Gives each API one provider sells and its rank on each on Datacircle's benchmark (https://datacircle.dev), with its best plan there."""
    return await _api.get(_api.provider(slug))


FUNCTIONS = {
    datacircle_list_apis: "List the GTM APIs",
    datacircle_best_plans: "Who is best for an API",
    datacircle_search_plans: "Search the plans",
    datacircle_provider: "One provider on every API",
}


def datacircle_tools() -> list[Tool]:
    """The four tools, new each call, for a server's add_tool: read-only, calling the API on the internet."""
    return [Tool.from_function(function, name=function.__name__, description=function.__doc__,
                               annotations=ToolAnnotations(title=title, readOnlyHint=True, destructiveHint=False,
                                                           idempotentHint=True, openWorldHint=True))
            for function, title in FUNCTIONS.items()]


def add_datacircle_tools(mcp: Any) -> list[Tool]:
    """Adds the four tools to a FastMCP server beside its own, and gives them as the server holds them."""
    return [mcp.add_tool(tool) for tool in datacircle_tools()]
