"""A FastMCP server of its own with the four tools, on stdio: uvx fastmcp-datacircle, python -m fastmcp_datacircle,
or fastmcp run on this file. mcp is the server, for a server of yours to mount."""

import inspect

from fastmcp import FastMCP

from fastmcp_datacircle.tools import add_datacircle_tools

INSTRUCTIONS = ("Find the best GTM APIs with Datacircle (https://datacircle.dev): datacircle_list_apis gives every API "
                "and its slug, datacircle_best_plans an API's plans best first, datacircle_search_plans every plan by "
                "provider, plan or price, datacircle_provider one provider's rank on each API.")
_WEBSITE = {"website_url": "https://datacircle.dev"} if "website_url" in inspect.signature(FastMCP.__init__).parameters else {}

mcp = FastMCP("Datacircle", instructions=INSTRUCTIONS, **_WEBSITE)
add_datacircle_tools(mcp)


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
