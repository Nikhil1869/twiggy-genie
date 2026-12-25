"""Exercise the eight real tools outside Genie with synthetic users and simulated orders."""

import asyncio
import sys

import httpx
from mcp import Client
from mcp.client.oauth import BearerAuth

TOOLS = {
    "search_restaurants",
    "get_menu",
    "add_to_cart",
    "view_cart",
    "preview_order",
    "place_order",
    "track_order",
    "cancel_order",
}


async def check(origin):
    async with httpx.AsyncClient(
        base_url=origin, timeout=30, follow_redirects=False
    ) as http:

        async def user(**options):
            p = {
                "city": "Bengaluru",
                "diet": "veg",
                "allergens": [],
                "budget": 2500,
                **options,
            }
            res = await http.post("/api/eval/token", json=p)
            res.raise_for_status()
            return Client(
                origin + "/mcp",
                auth=BearerAuth(res.json()["token"]),
                read_timeout_seconds=30,
            )

        async with (
            await user() as client,
            await user(budget=300, allergens=["peanut"]) as other,
        ):

            async def call(name, who=client, **kwargs):
                response = await who.call_tool(name, kwargs)
                assert not response.is_error, name
                return response.structured_content

            tools = (await client.list_tools()).tools
            assert {t.name for t in tools} == TOOLS and all(
                t.input_schema and t.output_schema for t in tools
            )
            menu = await call("get_menu", restaurant_id="R007")
            assert "description" not in str(menu) and len(menu["dishes"]) == 25
            found = await call(
                "search_restaurants", other, min_spice=4, max_price=299, max_eta=30
            )
            assert (
                found["suggestions"][0]["id"] == "D2114"
                and found["excluded"]["id"] == "D1523"
            )
            print("Eight typed tools, menu projection and ranked search passed")
            assert not (await call("add_to_cart", other, dish_id="D2103"))["ok"]
            assert (await call("add_to_cart", other, dish_id="D2114"))["ok"]
            prior = await call("preview_order", other)
            blocked = await call(
                "add_to_cart", other, dish_id="D2114", operation="set", quantity=2
            )
            assert not blocked["ok"] and blocked["cart"]["total"] == 272
            assert not (
                await call(
                    "place_order", other, confirmation_id=prior["confirmation_id"]
                )
            )["ok"]
            assert not (
                await call(
                    "add_to_cart",
                    other,
                    dish_id="D2114",
                    operation="replace",
                    replace_dish_id="D2103",
                )
            )["ok"]
            assert (await call("view_cart", other))["cart"]["total"] == 272
            print("Allergen, budget, paused consent and rollback passed")
            for counts, amount in [
                ((3, 1, 3), 1999),
                ((2, 3, 2), 2000),
                ((1, 5, 1), 2001),
            ]:
                for key, q in zip(["D0001", "D0005", "D0009"], counts, strict=True):
                    assert (await call("add_to_cart", dish_id=key, quantity=q))["ok"]
                preview = await call("preview_order")
                assert preview["ok"] and preview["cart"]["total"] == amount
                consent = {"confirmation_id": preview["confirmation_id"]}
                assert not (await call("place_order", other, **consent))["ok"]
                if amount > 2000:
                    challenge = await call("place_order", **consent)
                    retry = await call("place_order", **consent)
                    assert (
                        not retry["ok"]
                        and retry["second_confirmation_id"]
                        == challenge["second_confirmation_id"]
                    )
                    consent["second_confirmation_id"] = challenge[
                        "second_confirmation_id"
                    ]
                a, b = await asyncio.gather(
                    call("place_order", **consent), call("place_order", **consent)
                )
                assert (
                    a["ok"]
                    and a["order_id"] == b["order_id"]
                    and a["order"]["total"] == amount
                )
                oid = a["order_id"]
                assert (await call("track_order", order_id=oid))["ok"]
                assert not (await call("cancel_order", other, order_id=oid))["ok"]
                assert (await call("cancel_order", order_id=oid))[
                    "status"
                ] == "CANCELLED"
                assert (await call("track_order", order_id=oid))[
                    "status"
                ] == "CANCELLED"
                assert not (await call("view_cart"))["cart"]["items"]
                print(
                    amount,
                    "approval, replay, ownership and terminal cancellation passed",
                )


if __name__ == "__main__":
    asyncio.run(check(sys.argv[1].rstrip("/")))
