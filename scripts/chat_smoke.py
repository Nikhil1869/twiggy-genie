"""Check the web agent over real HTTP. Explicitly distinguish Groq from limited grammar."""

import json
import sys

import httpx

HINDI = (
    "₹300 se kam mein kuch spicy veg chahiye, 30 minute ke andar. Peanut bilkul nahi."
)


def send(client, ws, **payload):
    body = {"revision": ws["cart"]["revision"], "version": ws["version"], **payload}
    events = []
    with client.stream("POST", "/api/genie", json=body) as response:
        response.raise_for_status()
        for line in response.iter_lines():
            if line.startswith("data: "):
                events.append(json.loads(line[6:]))
    assert events and events[-1]["type"] == "result", events[-1]["type"]
    assert not any(
        s in str(events)
        for s in (
            "confirmation_id",
            "Bearer ",
            "password_hash",
            "second_confirmation_id",
        )
    )
    print(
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
        if ws["chat_enabled"]:
            assert any(
                e["type"] == "language" and e["status"] == "done" for e in events
            )
        if not ws["cart"]["items"] and ws["choices"]:
            ws, _ = send(client, ws, action="add", dish_id=ws["choices"][0]["id"])
        assert ws["cart"]["items"][0]["id"] == "D2114" and ws["preview"]
        assert ws["excluded"]["id"] == "D1523"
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
        ws, events = send(client, ws, action="cancel", order_id=ws["latest"])
        assert any(
            e["type"] == "order" and e["order"]["status"] == "CANCELLED" for e in events
        )
        print(
            "Hinglish, guarded recovery, fresh consent, tracking and cancellation passed"
        )


if __name__ == "__main__":
    check(sys.argv[1].rstrip("/"), "--require-groq" in sys.argv)
