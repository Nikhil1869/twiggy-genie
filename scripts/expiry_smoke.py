"""Check real five-minute expiry using a fresh synthetic account and the server clock."""

import asyncio
import sys

import httpx
from mcp import Client
from mcp.client.oauth import BearerAuth


async def check(origin):
    profile = {"city": "Bengaluru", "diet": "veg", "budget": 2500, "allergens": []}
    async with httpx.AsyncClient(timeout=35) as http:
        response = await http.post(origin + "/api/eval/token", json=profile)
        response.raise_for_status()
        token = response.json()["token"]

    def connect():
        return Client(origin + "/mcp", auth=BearerAuth(token), read_timeout_seconds=30)

    async with connect() as client:

        async def call(name, **args):
            result = await client.call_tool(name, args)
            assert not result.is_error, name
            return result.structured_content

        assert (await call("add_to_cart", dish_id="D0001", quantity=6))["ok"]
        first = await call("preview_order")
        confirmation = first["confirmation_id"]
        challenge = await call("place_order", confirmation_id=confirmation)
        assert challenge["code"] == "second_confirmation_required"
    print("Waiting for both approvals to expire", flush=True)
    await asyncio.sleep(302)
    async with connect() as client:
        expired = await call(
            "place_order",
            confirmation_id=confirmation,
            second_confirmation_id=challenge["second_confirmation_id"],
        )
        assert expired["code"] == "expired" and not expired["ok"]
        assert (await call("view_cart"))["cart"]["total"] == 2058
        assert (await call("preview_order"))["confirmation_id"] != confirmation
        print("Expired second confirmation rejected, cart retained, new ID issued")


if __name__ == "__main__":
    asyncio.run(check(sys.argv[1].rstrip("/")))
