"""Race a click and a typed confirmation twice through the deployed agent."""

import json
import sys
from concurrent.futures import ThreadPoolExecutor

import httpx


def check(base):
    with httpx.Client(base_url=base, timeout=55) as c:
        token = c.post(
            "/api/eval/token",
            json={"city": "Bengaluru", "diet": "veg", "allergens": [], "budget": 2500},
        ).json()["token"]
        c.headers["Authorization"] = "Bearer " + token

        def turn(ws, **args):
            response = c.post(
                "/api/genie",
                json={
                    "revision": ws["cart"]["revision"],
                    "version": ws["version"],
                    **args,
                },
            )
            response.raise_for_status()
            assert (
                token not in response.text
                and "confirmation_id" not in response.text
                and "challenge" not in response.text
            )
            event = json.loads(
                [
                    line[6:]
                    for line in response.iter_lines()
                    if line.startswith("data: ")
                ][-1]
            )
            print(event.get("message"))
            return event["workspace"]

        start = c.get("/api/workspace").json()
        ws = turn(start, action="add", dish_id="D0001", quantity=6)
        assert (
            ws["cart"]["total"] == 2058
            and ws["preview"]["high"]
            and not ws["preview"]["second"]
        )
        with ThreadPoolExecutor(2) as ex:
            rs = [
                ex.submit(turn, ws, action="confirm"),
                ex.submit(turn, ws, text="yes"),
            ]
            for future in rs:
                future.result()
        assert not c.get("/api/orders").json()
        next_ws = c.get("/api/workspace").json()
        assert next_ws["preview"]["second"]
        with ThreadPoolExecutor(2) as ex:
            rs = [
                ex.submit(turn, next_ws, action="confirm"),
                ex.submit(turn, next_ws, text="haan"),
            ]
            for future in rs:
                future.result()
        records = c.get("/api/orders").json()
        assert len(records) == 1 and records[0]["total"] == 2058
        current = c.get("/api/workspace").json()
        assert not current["cart"]["items"]
        current = turn(current, action="review_cancel", order_id=records[0]["order_id"])
        turn(current, action="cancel", order_id=records[0]["order_id"])
        assert c.get("/api/orders").json()[0]["status"] == "CANCELLED"
        print(
            "Separate approvals, simultaneous click/yes, no exposed IDs, exactly one order, cancellation verified"
        )


if __name__ == "__main__":
    check(sys.argv[1].rstrip("/"))
