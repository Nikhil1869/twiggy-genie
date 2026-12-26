"""Guard catalogue matching, contextual navigation and explicit per-account memory."""

import asyncio
from types import SimpleNamespace

import pytest

from backend import auth, catalogue, commerce, genie, interpreter, language, site
from backend.database import database
from backend.schemas import Profile


@pytest.fixture(autouse=True)
def local():
    assert database().url.host in {"localhost", "127.0.0.1"}


def fresh(**kwargs):
    token = auth.register(
        Profile(**{"city": "Bengaluru", "diet": "veg", "allergens": [], **kwargs})
    )
    return auth.lookup(token), token


@pytest.mark.parametrize(
    "text,query,count",
    [
        ("show me dosas for three", "dosa", 3),
        ("Mujhe do masala dosa dikhao", "masala dosa", 2),
        ("find chole bhature below 450", "chole bhature", 1),
        ("order two grilled chicken bowls", "grilled chicken bowl", 2),
        ("Jain lunch without milk", None, 1),
        ("show South Indian food", None, 1),
    ],
)
def test_catalogue_phrases(text, query, count):
    p = language.parse(text)
    assert p and (p.query, p.quantity) == (query, count)


@pytest.mark.parametrize(
    "text",
    [
        "tell me about dosa",
        "I do not want fried rice",
        "order 123 dosa",
        "write a recipe for spicy dosa",
        "what is soy?",
        "swap it for a milder one",
        "order from Some Cafe",
    ],
)
def test_no_partial_intent(text):
    assert language.parse(text) is None


def test_saved_tastes_rank_but_cannot_relax_filters():
    a, token = fresh(allergens=["soy"])
    b, _ = fresh()
    pref = Profile(**dict(a["profile"], preferred_spice=0, preferred_cuisine="Chinese"))
    auth.replace_profile(pref, a, a["revision"])
    saved = auth.lookup(token)
    assert saved["profile"]["preferred_spice"] == 0
    assert b["profile"]["preferred_spice"] is None
    result = catalogue.search(saved["profile"], user=saved)
    assert result.suggestions[0].spice_level == 0
    assert all("soy" not in d.allergens for d in result.suggestions)
    assert site.command("remember I like south Indian food") == (
        "profile",
        {"preferred_cuisine": "South Indian"},
    )
    assert site.command("Set my spice level to 3") == (
        "profile",
        {"preferred_spice": 3},
    )
    assert site.command("forget my preferences")[1] == {
        "preferred_cuisine": None,
        "preferred_spice": None,
    }


@pytest.mark.parametrize("city", ["Chennai", "Bengaluru", "Mumbai"])
def test_alternative_only_after_request(city, monkeypatch):
    user, _ = fresh(city=city, budget=400)
    uid = user["id"]
    monkeypatch.setattr(
        interpreter, "interpret", lambda *a: pytest.fail("unexpected model")
    )

    class Client:
        async def call_tool(self, name, args):
            if name == "search_restaurants":
                result = catalogue.search(user["profile"], user=user, **args)
            elif name == "get_menu":
                result = catalogue.menu(user["profile"], **args)
            else:
                pytest.fail(name)
            return SimpleNamespace(
                is_error=False, structured_content=result.model_dump()
            )

    def send(text):
        req = genie.Turn(text=text, revision=0, version=genie.read(uid)["version"])
        return asyncio.run(genie.turn(uid, req, Client(), lambda *a, **kw: None))

    assert "soy" in send("show chinese food without soy")
    assert not genie.read(uid)["choices"]
    assert "different dishes" in send("aur dikhao")
    state = genie.read(uid)
    assert state["choices"] and not state["preview"] and not state["cart"]["items"]
    assert all(
        "soy" not in x["allergens"] and x["price"] <= 400 and x["veg_type"] == "veg"
        for x in state["choices"]
    )
    assert not commerce.view(uid).cart.items


def test_reference_quantity_and_caps():
    assert site.cart_command(
        "pehla wala add karo", None, [{"id": "D0777", "quantity": 2}]
    ) == {"operation": "add", "dish_id": "D0777", "quantity": 2}
    p = language.parse("show me spicy veg under ₹300 without dairy")
    rule = interpreter.restrictions("show me spicy veg under ₹300 without dairy", p)
    assert (
        rule.exclusive
        and rule.budget == 300
        and rule.diet == "veg"
        and rule.allergens == ["dairy"]
    )
    assert (
        site.cart_command(
            "add the second one", None, [{}, {"id": "D1234", "quantity": 3}]
        )["quantity"]
        == 3
    )
