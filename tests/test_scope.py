"""Exercise interpreter omissions against the local v1 catalogue. No provider calls."""

import asyncio
from types import SimpleNamespace

import pytest

from backend import auth, catalogue, commerce, genie, interpreter, orders
from backend.database import database
from backend.schemas import Profile


@pytest.fixture
def user():
    assert database().url.host in ("localhost", "127.0.0.1")
    return auth.lookup(
        auth.register(Profile(city="Bengaluru", diet="veg", allergens=["soy"]))
    )


@pytest.mark.parametrize(
    "text,query,cuisine",
    [
        ("show a dessert under 150", None, "Desserts"),
        ("Chinese food without soy", "Chinese food", "Chinese"),
        ("give me something North Indian", None, "North Indian"),
        ("chicken biryani for two", "chicken biryani", "Biryani"),
        ("Get me something spicy", None, None),
    ],
)
def test_preserve_categories(user, text, query, cuisine):
    scope = catalogue.requested_scope(text, query)
    assert scope.get("cuisine") == cuisine
    if query == "chicken biryani":
        assert scope["query"] == query
    found = catalogue.search(user["profile"], user=user, **scope)
    if cuisine:
        assert all(s.cuisine == cuisine for s in found.restaurants)
    if cuisine == "Chinese":
        assert found.restaurants and not found.suggestions
    if cuisine == "Desserts":
        assert found.suggestions


@pytest.mark.parametrize(
    "name,expected",
    [
        ("Sweet Corner 8", None),
        ("Missing Cafe 123", None),
        ("Sweet Corner 85", "R085"),
        ("R085", "R085"),
    ],
)
def test_missing_or_exact_store(user, monkeypatch, name, expected):
    uid = user["id"]
    monkeypatch.setattr(interpreter, "configure", lambda: True)
    monkeypatch.setattr(
        interpreter, "interpret", lambda *a: interpreter.basic("get me veg")
    )

    class Client:
        async def call_tool(self, tool, args):
            if tool == "search_restaurants":
                result = catalogue.search(user["profile"], user=user, **args)
            elif tool == "get_menu":
                result = catalogue.menu(user["profile"], **args)
            elif tool == "add_to_cart":
                result = commerce.edit(uid, **args)
            elif tool == "preview_order":
                result = commerce.preview(uid, **args)
            else:
                pytest.fail(tool)
            return SimpleNamespace(
                is_error=False, structured_content=result.model_dump()
            )

    req = genie.Turn(text=f"Order from {name}, choose something", revision=0, version=0)
    message = asyncio.run(genie.turn(uid, req, Client(), lambda *a, **kw: None))
    ws = genie.read(uid)
    if expected:
        assert ws["preview"] and ws["cart"]["items"][0]["restaurant_id"] == expected
    else:
        assert "exact open restaurant" in message
        assert not ws["choices"] and not ws["preview"] and not ws["cart"]["items"]
    assert not orders.history(uid)


def test_model_failure_then_direct_recovery(user, monkeypatch):
    uid = user["id"]
    commerce.edit(uid, "D2114")
    old = commerce.preview(uid)
    monkeypatch.setattr(interpreter, "configure", lambda: True)

    def fail(*args):
        raise interpreter.Unavailable("Timeout")

    monkeypatch.setattr(interpreter, "interpret", fail)
    req = genie.Turn(
        text="please change my meal", revision=1, version=genie.read(uid)["version"]
    )
    with pytest.raises(interpreter.Unavailable):
        asyncio.run(genie.turn(uid, req, None, lambda *a, **kw: None))
    assert not orders.place(uid, old.confirmation_id).ok
    assert not orders.history(uid) and commerce.view(uid).cart.total == 272
    assert orders.place(uid, commerce.preview(uid).confirmation_id).ok
    assert len(orders.history(uid)) == 1
