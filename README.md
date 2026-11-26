# fastmcp-datacircle

Find the best GTM APIs. We benchmark all the GTM APIs and we put the results on our website.

Our website: https://datacircle.dev

This package gives [FastMCP](https://github.com/PrefectHQ/fastmcp) servers four tools that call Datacircle's public API, https://api.datacircle.dev/v1. You need no key and no account.

| Tool | Gives | Call |
| --- | --- | --- |
| `datacircle_list_apis` | Every GTM API on Datacircle, with the API's slug, number of plans, number of providers and best plan | `GET /apis` |
| `datacircle_best_plans` | One API's plans, sorted by score out of 100, best first. Each plan comes with a rank and a price per 1,000 calls | `GET /apis/{slug}/best` |
| `datacircle_search_plans` | Plans that match a provider or plan name, on all APIs or on one API. You can sort them by score, provider or price | `GET /plans` |
| `datacircle_provider` | The APIs a provider sells, and the provider's rank on each API | `GET /providers/{slug}` |

## Install

```bash
pip install fastmcp-datacircle
```

The package needs FastMCP 2.14 or later and Python 3.10 or later.

## Add the tools to your server

```python
from fastmcp import FastMCP
from fastmcp_datacircle import add_datacircle_tools

mcp = FastMCP("My server")


@mcp.tool
def hello(name: str) -> str:
    return f"Hello, {name}!"


add_datacircle_tools(mcp)

if __name__ == "__main__":
    mcp.run()
```

Your server now has your tools and our four tools. Run your server as you run any FastMCP server, for example `fastmcp run server.py`.

To add a few of our tools, add each tool by name:

```python
from fastmcp_datacircle import datacircle_tools

for tool in datacircle_tools():
    if tool.name in ("datacircle_best_plans", "datacircle_search_plans"):
        mcp.add_tool(tool)
```

## Run our server

The package comes with a server with four tools. The server runs on stdio:

```bash
uvx fastmcp-datacircle
```

To add our server to an MCP client, put this in the client's config:

```json
{
  "mcpServers": {
    "datacircle": {
      "command": "uvx",
      "args": ["fastmcp-datacircle"]
    }
  }
}
```

To call a tool from your terminal with the FastMCP CLI (FastMCP 3 or later):

```bash
fastmcp call --command "uvx fastmcp-datacircle" --target datacircle_best_plans --input-json '{"slug": "email-finder", "limit": 3}'
```

Mount our server on your server:

```python
from fastmcp import FastMCP
from fastmcp_datacircle.server import mcp as datacircle

mcp = FastMCP("My server")
mcp.mount(datacircle)
```

## Call a tool yourself

Each tool is an async function:

```python
import asyncio

from fastmcp_datacircle import datacircle_best_plans

result = asyncio.run(datacircle_best_plans("email-finder", limit=3))
print(result["plans"][0])
```

Each tool returns our API's answer as a Python dict. FastMCP sends the client the dict as JSON.

## Tool output

Each plan comes with a rank, provider, plan, score, price per 1,000 (`perThousand`, in dollars) and a page on datacircle.dev. That page lists every field.

You can give a provider's name in place of a slug. The tool turns `Bright Data` into `bright-data`.

For an unknown slug, the tool raises a `DatacircleError` with the API's error message. `DatacircleError` is a FastMCP `ToolError`. The client gets the error message even with your server set to hide error details. The error message for an unknown API slug lists every valid slug. The client can then pick a valid slug and call the tool again. Each tool's schema gives the range of each number. The tool checks each value before the API call. For a number out of range, the tool raises an error and skips the API call.

## Network

Each tool makes one HTTPS GET request to https://api.datacircle.dev/v1 and no other network calls. The request holds only the tool's input. The API takes up to 60 calls a minute from one IP address. If the API says to wait, the tool waits up to a minute. The tool waits at most once per call. All plans are in one file at https://datacircle.dev/datacircle.json.

## Links

- Datacircle: https://datacircle.dev
- The API: https://datacircle.dev/api
- The API's spec: https://api.datacircle.dev/v1/openapi.json
- Meaning of each key: https://datacircle.dev/fields

MIT license.
