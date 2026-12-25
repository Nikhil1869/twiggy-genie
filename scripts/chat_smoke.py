"""Check the web agent over real HTTP. Explicitly distinguish Groq from limited grammar."""

import json
import sys
from time import monotonic

import httpx

HINDI = (
    "₹300 se kam mein kuch spicy veg chahiye, 30 minute ke andar. Peanut bilkul nahi."
)


def send(client, ws, **payload):
    body = {"revision": ws["cart"]["revision"], "version": ws["version"], **payload}
    events = []
    started = monotonic()
    arrival = []
    with client.stream("POST", "/api/genie", json=body) as response:
        response.raise_for_status()
        for line in response.iter_lines():
            if line.startswith("data: "):
                arrival.append(round(1000 * (monotonic() - started)))
                events.append(json.loads(line[6:]))
    assert events and events[0]["type"] == "start" and events[-1]["type"] == "result"
    assert not any(
        s in str(events)
        for s in (
            "confirmation_id",
            "Bearer ",
            "password_hash",
            "gsk_",
            "second_confirmation_id",
        )
    )
    print(
        f"First event {arrival[0]} ms, result {arrival[-1]} ms",
        [
            (e.get("name", e["type"]), e.get("status"))
            for e in events
            if e["type"] in ("tool", "language")
        ],
        events[-1]["message"],
    )
    return events[-1]["workspace"], events


def check(origin, require_groq=False):
    with httpx.Client(base_url=origin, timeout=50) as client:
        p = {"diet": "veg", "allergens": [], "city": "Bengaluru", "budget": 500}
        client.headers["Authorization"] = (
            "Bearer " + client.post("/api/eval/token", json=p).json()["token"]
        )
        ws = client.get("/api/workspace").json()
        if require_groq:
            assert ws["chat_enabled"], "Groq is not configured"
        print("Mode:", "Groq" if ws["chat_enabled"] else "limited catalogue grammar")
        ws, events = send(client, ws, text=HINDI)
        if require_groq or ws["chat_enabled"]:
            assert [e["status"] for e in events if e["type"] == "language"] == [
                "running",
                "done",
            ], "Groq interpretation did not complete"
        assert [(e["name"], e["status"]) for e in events if e["type"] == "tool"] == [
            (name, status)
            for name in (
                "search_restaurants",
                "get_menu",
                "add_to_cart",
                "preview_order",
            )
            for status in ("running", "done")
        ], "Expected a single-turn cart preview with a complete trace"
        assert ws["cart"]["budget"] == 300 and ws["cart"]["exclusive"]
        assert ws["cart"]["max_eta"] == 30
        assert ws["cart"]["items"][0]["id"] == "D2114" and ws["preview"]
        assert ws["excluded"]["id"] == "D1523" and "peanut" in ws["excluded"]["reason"]
        stale = ws
        ws, _ = send(client, ws, text="make it two")
        assert ws["cart"]["total"] == 272 and not ws["preview"]
        ws, _ = send(client, stale, text="yes")
        assert not ws["latest"]
        ws, _ = send(client, ws, text="Increase my budget to ₹550 for this order.")
        assert ws["cart"]["total"] == 544 and ws["preview"]
        ws, _ = send(client, ws, text="yes")
        assert ws["latest"] and not ws["cart"]["items"]
        assert len(client.get("/api/orders").json()) == 1
        with client.stream(
            "GET", "/api/orders/" + ws["latest"] + "/events"
        ) as response:
            response.raise_for_status()
            first = next(
                line for line in response.iter_lines() if line.startswith("data: ")
            )
            assert json.loads(first[6:])["order"]["order_id"] == ws["latest"]
        ws, events = send(client, ws, action="review_cancel", order_id=ws["latest"])
        assert any(e.get("kind_name") == "cancel" for e in events)
        ws, events = send(client, ws, action="cancel", order_id=ws["latest"])
        assert any(
            e["type"] == "order" and e["order"]["status"] == "CANCELLED" for e in events
        )
        print(
            "Hinglish, guarded recovery, fresh consent, tracking and cancellation passed"
        )


if __name__ == "__main__":
    check(sys.argv[1].rstrip("/"), "--require-groq" in sys.argv)
