"""Use only a synthetic evaluator profile. Never print tokens."""

import asyncio
import sys

import httpx
from mcp import Client
from mcp.client.oauth import BearerAuth

PROFILE = {"diet": "veg", "allergens": ["peanut"], "city": "Bengaluru", "budget": 500}


async def smoke(origin):
    async with httpx.AsyncClient(
        base_url=origin, timeout=30, follow_redirects=False
    ) as http:
        assert (await http.post("/mcp", json={})).status_code == 401
        reply = await http.post("/api/eval/token", json=PROFILE)
        reply.raise_for_status()
        token = reply.json()["token"]
        print("Anonymous rejected, evaluator created")
        async with Client(
            origin + "/mcp", auth=BearerAuth(token), read_timeout_seconds=30
        ) as client:
            tools = await client.list_tools()
            print("Tools:", [t.name for t in tools.tools])
            assert all(t.input_schema and t.output_schema for t in tools.tools)
            menu = await client.call_tool("get_menu", {"restaurant_id": "R001"})
            assert not menu.is_error, menu.content
            data = menu.structured_content
            assert len(data["dishes"]) == 25 and data["dishes"][0]["id"] == "D0001"
            filtered = await client.call_tool(
                "search_restaurants", {"veg": True, "max_eta": 19, "max_price": 272}
            )
            assert not filtered.is_error, filtered.content
            assert "R085" in [
                r["id"] for r in filtered.structured_content["restaurants"]
            ]
            print("Menu R001 and filtered search passed")

        async def check_city(city):
            created = await http.post("/api/eval/token", json={**PROFILE, "city": city})
            created.raise_for_status()
            async with Client(
                origin + "/mcp",
                auth=BearerAuth(created.json()["token"]),
                read_timeout_seconds=30,
            ) as scoped:
                matches = await scoped.call_tool("search_restaurants", {})
                assert not matches.is_error
                assert {
                    r["city"] for r in matches.structured_content["restaurants"]
                } == {city}

        await asyncio.gather(check_city("Bengaluru"), check_city("Pune"))
        print("Concurrent users received only their own city's restaurants")


if __name__ == "__main__":
    asyncio.run(smoke(sys.argv[1].rstrip("/")))
