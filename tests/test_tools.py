"""Offline tests: the tools against a local stand-in for the API on 127.0.0.1, by each tool's own call and by FastMCP's
in-memory Client, on a server of the app's own beside its tool, on a server that masks error details, and on the
package's own server, mounted."""

import asyncio
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

import pytest
from fastmcp import Client, FastMCP

import fastmcp_datacircle as dc
from fastmcp_datacircle import _api
from fastmcp_datacircle.server import mcp as datacircle_server

NAMES = ["datacircle_list_apis", "datacircle_best_plans", "datacircle_search_plans", "datacircle_provider"]
PLAN = {"api": "Employee email", "rank": 1, "provider": "Hunter", "plan": "Starter", "score": 80.1, "perThousand": 4.9,
        "page": "https://datacircle.dev/x", "terms": "long", "aggregators": ["a"]}
BRIEF = {key: value for key, value in PLAN.items() if key not in ("terms", "aggregators")}
SEEN = []
BUSY = []


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def reply(self, status, body, headers=None):
        data = json.dumps(body).encode()
        self.send_response(status)
        for key, value in {"Content-Type": "application/json", "Content-Length": str(len(data)), **(headers or {})}.items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        url = urlparse(self.path)
        query = {key: values[0] for key, values in parse_qs(url.query).items()}
        SEEN.append((url.path, query, self.headers.get("User-Agent")))
        if url.path == "/v1/plans" and query.get("query") == "busy" and len(BUSY) % 2 == 0:
            BUSY.append(1)
            return self.reply(429, {"error": "slow down"}, {"Retry-After": "1"})
        if url.path == "/v1/plans" and query.get("query") == "busy":
            BUSY.append(1)
        if url.path == "/v1/apis":
            return self.reply(200, [{"api": "Employee email", "slug": "email-finder", "plans": 9, "providers": 3, "extra": 1},
                                    {"api": "Employee profile", "slug": "linkedin-profile", "plans": 4, "providers": 2}])
        if url.path == "/v1/apis/email-finder/best":
            return self.reply(200, {"api": "Employee email", "slug": "email-finder", "total": 1, "plans": [PLAN]})
        if url.path.startswith("/v1/apis/"):
            return self.reply(404, {"error": "no API has the slug nope", "slugs": ["email-finder", "linkedin-profile"]})
        if url.path == "/v1/plans" and query.get("query") == "down":
            return self.reply(503, {"error": "down for a minute"})
        if url.path == "/v1/plans":
            return self.reply(200, {"total": 1, "offset": 0, "plans": [PLAN]})
        if url.path == "/v1/providers/bright-data":
            return self.reply(200, {"provider": "Bright Data", "slug": "bright-data", "apis": [
                {"api": "Employee email", "slug": "email-finder", "rank": 4, "bestPage": "https://datacircle.dev/b",
                 "plans": [{**PLAN, "rank": 9, "plan": "Big"}, {**PLAN, "rank": 4, "plan": "Small"}, {**PLAN, "rank": None}]}]})
        return self.reply(404, {"error": "no provider has the slug " + url.path.rsplit("/", 1)[-1]})


@pytest.fixture(autouse=True)
def stand_in(monkeypatch):
    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setattr(_api, "BASE_URL", f"http://127.0.0.1:{server.server_address[1]}/v1")
    SEEN.clear()
    yield
    server.shutdown()


def apps_server(**options):
    """An app's own server: its own tool, then ours."""
    mcp = FastMCP("mine", **options)

    @mcp.tool
    def hello(name: str) -> str:
        return f"hi {name}"
    added = dc.add_datacircle_tools(mcp)
    assert [tool.name for tool in added] == NAMES
    return mcp


def branch(field):
    """A nullable parameter's schema of its value: its first anyOf branch, the one inside when fastmcp 4.0 nests it."""
    while "anyOf" in field:
        field = field["anyOf"][0]
    return field


def answer(result):
    """A call's answer as the client reads it: its JSON text."""
    return json.loads(result.content[0].text)


def test_the_tools_a_client_sees():
    async def run():
        async with Client(apps_server()) as client:
            tools = [tool.model_dump(by_alias=True, exclude_none=True) for tool in await client.list_tools()]
        assert [tool["name"] for tool in tools] == ["hello", *NAMES]
        for tool in tools[1:]:
            schema = tool["inputSchema"]
            assert "https://datacircle.dev" in tool["description"]
            assert tool["annotations"]["readOnlyHint"] is True and tool["annotations"]["openWorldHint"] is True
            assert tool["annotations"]["title"]
            for name, field in schema["properties"].items():
                described = field.get("description") or field.get("anyOf", [{}])[0].get("description")  # fastmcp 4.0 nests it
                assert described and "\n" not in described, (tool["name"], name)
                assert ({"type": "null"} in field.get("anyOf", [])) == (name not in schema.get("required", []))
        by_name = {tool["name"]: tool["inputSchema"] for tool in tools}
        assert by_name["datacircle_best_plans"]["required"] == ["slug"]
        assert by_name["datacircle_provider"]["required"] == ["slug"]
        assert branch(by_name["datacircle_search_plans"]["properties"]["sort"])["enum"] == ["score", "provider", "price"]
        assert branch(by_name["datacircle_best_plans"]["properties"]["limit"])["maximum"] == 50
    asyncio.run(run())
    assert [tool.name for tool in dc.datacircle_tools()] == NAMES
    assert dc.__version__ in _api.USER_AGENT


def test_each_tool_by_its_own_call():
    async def run():
        found = await dc.datacircle_list_apis(query="profile", limit=1)
        assert found == {"total": 1, "apis": [{"api": "Employee profile", "slug": "linkedin-profile", "plans": 4, "providers": 2}]}
        assert (await dc.datacircle_list_apis())["total"] == 2
        best = await dc.datacircle_best_plans("Email Finder", 3)
        assert best["plans"] == [BRIEF] and best["slug"] == "email-finder"
        assert SEEN[-1][:2] == ("/v1/apis/email-finder/best", {"limit": "3"})
        assert (await dc.datacircle_search_plans(query="hunter", sort="price", limit=5, offset=0))["plans"] == [BRIEF]
        assert SEEN[-1][1] == {"query": "hunter", "sort": "price", "limit": "5", "offset": "0"}
        await dc.datacircle_search_plans()
        assert SEEN[-1][1] == {}
        provider = await dc.datacircle_provider("Bright Data")
        assert provider["apis"][0]["plans"] == 3 and provider["apis"][0]["best"]["plan"] == "Small"
    asyncio.run(run())
    assert all(agent == _api.USER_AGENT for _, _, agent in SEEN)


def test_a_clients_calls():
    async def run():
        async with Client(apps_server()) as client:
            assert (await client.call_tool("hello", {"name": "Ann"})).data == "hi Ann"
            result = await client.call_tool("datacircle_best_plans", {"slug": "email-finder", "limit": None})
            assert answer(result)["plans"] == [BRIEF] and result.structured_content["plans"] == [BRIEF]
            result = await client.call_tool("datacircle_search_plans", {"api": None, "query": None, "sort": "price",
                                                                        "limit": "2", "offset": None})
            assert answer(result)["total"] == 1 and SEEN[-1][1] == {"sort": "price", "limit": "2"}
            results = await asyncio.gather(client.call_tool("datacircle_list_apis", {"query": "email", "limit": 1}),
                                           client.call_tool("datacircle_provider", {"slug": "Bright Data"}))
            assert answer(results[0])["apis"][0]["slug"] == "email-finder" and answer(results[1])["slug"] == "bright-data"
    asyncio.run(run())


def test_refusals_in_words():
    async def run():
        with pytest.raises(dc.DatacircleError) as refused:
            await dc.datacircle_best_plans("nope")
        assert refused.value.status == 404
        assert "no API has the slug nope; the slugs: email-finder, linkedin-profile" in str(refused.value)
        with pytest.raises(dc.DatacircleError) as refused:
            await dc.datacircle_search_plans(query="down")
        assert refused.value.status == 503 and refused.value.retryable and "down for a minute" in str(refused.value)
        sent = len(SEEN)
        for bad in [dc.datacircle_best_plans("email-finder", 0), dc.datacircle_best_plans("email-finder", 2.5),
                    dc.datacircle_search_plans(sort="cheap"), dc.datacircle_search_plans(offset=-1),
                    dc.datacircle_best_plans(""), dc.datacircle_provider("  "), dc.datacircle_list_apis(limit=True)]:
            with pytest.raises(dc.DatacircleError):
                await bad
        assert len(SEEN) == sent  # no call made
        for masked in (False, True):  # a server that masks error details still gives the model our words
            async with Client(apps_server(mask_error_details=masked)) as client:
                result = await client.call_tool("datacircle_best_plans", {"slug": "nope"}, raise_on_error=False)
                assert result.is_error and "the slugs: email-finder, linkedin-profile" in result.content[0].text
                sent = len(SEEN)
                result = await client.call_tool("datacircle_best_plans", {"slug": "email-finder", "limit": 0},
                                                raise_on_error=False)
                assert result.is_error and "limit" in result.content[0].text and len(SEEN) == sent
    asyncio.run(run())


def test_waits_once_on_429():
    assert asyncio.run(dc.datacircle_search_plans(query="busy"))["total"] == 1
    assert [query.get("query") for _, query, _ in SEEN] == ["busy", "busy"]


def test_unreachable(monkeypatch):
    monkeypatch.setattr(_api, "BASE_URL", "http://127.0.0.1:9/v1")
    with pytest.raises(dc.DatacircleError) as refused:
        asyncio.run(dc.datacircle_list_apis())
    assert refused.value.retryable and "could not be reached" in str(refused.value)


def test_the_server_of_its_own_and_mounted():
    async def run():
        assert "datacircle_list_apis" in datacircle_server.instructions
        async with Client(datacircle_server) as client:
            assert [tool.name for tool in await client.list_tools()] == NAMES
            assert answer(await client.call_tool("datacircle_provider", {"slug": "bright-data"}))["slug"] == "bright-data"
        mine = FastMCP("mine")
        mine.mount(datacircle_server)
        async with Client(mine) as client:
            assert [tool.name for tool in await client.list_tools()] == NAMES
            assert answer(await client.call_tool("datacircle_best_plans", {"slug": "email-finder"}))["plans"] == [BRIEF]
    asyncio.run(run())
