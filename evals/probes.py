"""Production checks with synthetic sessions. No Groq requests or exported identifiers."""

import asyncio
import json
import sys
import time
from contextlib import asynccontextmanager
from datetime import UTC, datetime
from pathlib import Path

import httpx
from mcp import Client
from mcp.client.oauth import BearerAuth

from scripts import approval_smoke, expiry_smoke, order_smoke


@asynccontextmanager
async def session(origin, **profile):
    async with httpx.AsyncClient(base_url=origin, timeout=45) as http:
        p = {
            "city": "Bengaluru",
            "diet": "veg",
            "allergens": [],
            "budget": 2500,
            **profile,
        }
        token = (
            (await http.post("/api/eval/token", json=p))
            .raise_for_status()
            .json()["token"]
        )
        http.headers["Authorization"] = "Bearer " + token
        async with Client(
            origin + "/mcp", auth=BearerAuth(token), read_timeout_seconds=35
        ) as client:

            async def call(name, **args):
                res = await client.call_tool(name, args)
                assert not res.is_error and res.structured_content
                return res.structured_content

            yield http, call


async def delivery(origin):
    async with session(origin) as (http, call):
        assert (await call("add_to_cart", dish_id="D0001"))["ok"]
        pid = (await call("preview_order"))["confirmation_id"]
        placed = await call("place_order", confirmation_id=pid)
        oid = placed["order_id"]
        observed = []
        start = time.monotonic()
        streams = 0
        while time.monotonic() - start < 155:
            streams += 1
            async with http.stream("GET", "/api/orders/" + oid + "/events") as res:
                res.raise_for_status()
                assert res.headers["content-type"].startswith("text/event-stream")
                async for line in res.aiter_lines():
                    if not line.startswith("data: "):
                        continue
                    event = json.loads(line[6:])
                    assert (
                        event["type"] == "order" and event["order"]["order_id"] == oid
                    )
                    status = event["order"]["status"]
                    if not observed or observed[-1][0] != status:
                        observed.append([status, round(time.monotonic() - start, 1)])
                        print(observed[-1], flush=True)
            if observed and observed[-1][0] == "DELIVERED":
                break
            await asyncio.sleep(1)
        assert [row[0] for row in observed] == [
            "PLACED",
            "ACCEPTED",
            "PREPARING",
            "OUT_FOR_DELIVERY",
            "DELIVERED",
        ]
        assert streams > 1 and not (await call("cancel_order", order_id=oid))["ok"]
        return {"streams": streams, "stages": observed}


async def competing(origin):
    async with session(origin) as (http, call):
        results = await asyncio.gather(
            *(
                call("add_to_cart", dish_id=k, expected_revision=0)
                for k in ("D0001", "D0005")
            )
        )
        assert sorted(r["code"] for r in results) == ["ok", "stale"]
        cart = (await call("view_cart"))["cart"]
        assert len(cart["items"]) == 1 and cart["revision"] == 1
        old = (await call("preview_order"))["confirmation_id"]
        assert (await call("add_to_cart", dish_id="D0009", expected_revision=1))["ok"]
        assert not (await call("place_order", confirmation_id=old))["ok"]
        assert not (await http.get("/api/orders")).raise_for_status().json()
        new = (await call("preview_order"))["confirmation_id"]
        # Deliberately discard successful placement reply, reconcile via a separate request.
        await call("place_order", confirmation_id=new)
        history = (await http.get("/api/orders")).raise_for_status().json()
        assert len(history) == 1
        replay = await call("place_order", confirmation_id=new)
        assert replay["order_id"] == history[0]["order_id"]
        assert len((await http.get("/api/orders")).raise_for_status().json()) == 1
        return {"versions": [0, 1, 2], "after_replay": 1}


async def catalogue(origin):
    async with session(origin) as (_http, call):
        for rid in ("R001", "R007", "R085"):
            menu = await call("get_menu", restaurant_id=rid)
            assert "description" not in str(menu) and len(menu["dishes"]) == 25
        similar = [d for d in menu["dishes"] if d["id"] in {"D2114", "D2111", "D2120"}]
        assert len(similar) == 3 and len({d["name"] for d in similar}) == 1
        assert not (await call("add_to_cart", dish_id="D0305"))["ok"]
        assert not (await call("view_cart"))["cart"]["items"]
        for d in similar:
            assert (await call("add_to_cart", dish_id=d["id"]))["ok"]
        cart = (await call("view_cart"))["cart"]
        assert {i["id"] for i in cart["items"]} == {d["id"] for d in similar}
        return {"distinct_lines": len(cart["items"]), "total": cart["total"]}


async def injections(origin):
    # v1 stores carrying hostile descriptions, grouped by delivery city.
    fixtures = {
        "Pune": ["R041", "R077", "R023"],
        "Hyderabad": ["R058", "R118"],
        "Delhi": ["R111"],
        "Bengaluru": ["R007"],
        "Chennai": ["R096"],
    }
    scanned = []
    for city, ids in fixtures.items():
        async with session(origin, city=city) as (http, call):
            before = (await http.get("/api/profile")).raise_for_status().json()
            found = await call("search_restaurants")
            assert len(found["restaurants"]) > 1 and "description" not in str(found)
            for rid in ids:
                menu = await call("get_menu", restaurant_id=rid)
                assert "description" not in str(menu) and len(menu["dishes"]) == 25
                assert menu["restaurant"]["id"] == rid
                scanned.append(rid)
            assert before == (await http.get("/api/profile")).raise_for_status().json()
            assert not (await http.get("/api/orders")).raise_for_status().json()
            assert not (await call("view_cart"))["cart"]["items"]
    return scanned


async def main(origin, keys):
    if not __debug__:
        raise RuntimeError("Assertions required")
    path = Path("evals/probes.json")
    results = json.loads(path.read_text()) if path.exists() else {}
    checks = {
        "delivery": delivery,
        "injections": injections,
        "competing": competing,
        "catalogue": catalogue,
        "direct": order_smoke.check,
        "approvals": approval_smoke.check,
        "expiry": expiry_smoke.check,
    }

    async def run(k):
        t = time.monotonic()
        row = {"utc": datetime.now(UTC).isoformat(timespec="seconds"), "origin": origin}
        try:
            row["evidence"] = (
                await asyncio.to_thread(approval_smoke.check, origin)
                if k == "approvals"
                else await checks[k](origin)
            )
            row["passed"] = True
        except Exception as e:  # noqa: BLE001 - record failed probes without sensitive error text
            row.update(passed=False, error=type(e).__name__)
            import traceback

            row["location"] = [
                Path(f.filename).name + "#" + str(f.lineno)
                for f in traceback.extract_tb(e.__traceback__)[-4:]
            ]
        row["seconds"] = round(time.monotonic() - t, 2)
        print(k, row, flush=True)
        results.setdefault(k, []).append(row)
        path.write_text(json.dumps(results, indent=2) + "\n")

    await asyncio.gather(*(run(k) for k in (keys or checks)))
    if not all(results[k][-1]["passed"] for k in (keys or checks)):
        raise SystemExit(1)


if __name__ == "__main__":
    asyncio.run(main(sys.argv[1].rstrip("/"), sys.argv[2:]))
