"""Check live catalogue routing, account memory and Hinglish follow-ups without Groq."""

import sys

import httpx

from scripts.chat_smoke import send


def check(origin):
    for city in ["Chennai", "Bengaluru", "Mumbai"]:
        profile = {"city": city, "diet": "veg", "budget": 400, "allergens": []}
        with httpx.Client(base_url=origin, timeout=45) as client:
            token = (
                client.post("/api/eval/token", json=profile)
                .raise_for_status()
                .json()["token"]
            )
            client.headers["Authorization"] = "Bearer " + token
            state = client.get("/api/workspace").raise_for_status().json()
            state, _ = send(client, state, text="show Chinese food without soy")
            assert (
                not state["cart"]["items"]
                and not state["choices"]
                and not state["preview"]
            )
            state, events = send(client, state, text="aur dikhao")
            assert "different dishes" in events[-1]["message"]
            assert state["choices"] and all(
                x["veg_type"] == "veg"
                and x["price"] <= 400
                and "soy" not in x["allergens"]
                for x in state["choices"]
            )
            assert not state["cart"]["items"]
            print(city, "explicit alternatives remain eligible")
            if city != "Bengaluru":
                continue
            state, _ = send(client, state, action="reset")
            state, events = send(
                client, state, text="remember I prefer South Indian food"
            )
            patch = next(e["patch"] for e in events if e["type"] == "panel")
            assert patch["preferred_cuisine"] == "South Indian"
            assert not client.get("/api/profile").json().get("preferred_cuisine")
            saved = client.put(
                "/api/profile",
                json={
                    **profile,
                    **patch,
                    "preferred_spice": 4,
                    "allergens": ["peanut"],
                },
            )
            saved.raise_for_status()
            with httpx.Client(
                base_url=origin,
                headers={"Authorization": "Bearer " + token},
                timeout=45,
            ) as again:
                assert again.get("/api/profile").json()["preferred_spice"] == 4
                state = again.get("/api/workspace").json()
                state, _ = send(again, state, text="Mujhe masala dosa dikhao")
                first = state["choices"][0]
                state, _ = send(again, state, text="pehla wala add karo")
                assert state["cart"]["total"] == first["price"] and state["preview"]
                state, _ = send(again, state, text="do kar do")
                assert first["price"] * 2 > profile["budget"] and not state["preview"]
                assert state["cart"]["total"] == first["price"]
                state, _ = send(
                    again, state, text=f"budget ₹{first['price'] * 2} kar do"
                )
                assert state["cart"]["total"] == first["price"] * 2 and state["preview"]
                state, _ = send(again, state, text="haan")
                assert state["latest"] and len(again.get("/api/orders").json()) == 1
                assert again.get("/api/profile").json()["budget"] == 400
                print(
                    "Saved taste, two portions, one-order budget, renewed approval and history passed"
                )


if __name__ == "__main__":
    check(sys.argv[1].rstrip("/"))
