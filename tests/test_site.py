"""One-place assistant controls. Only synthetic users on the local database."""

import asyncio

import pytest
from fastapi import HTTPException

from backend import auth, commerce, genie, orders, site
from backend.database import database
from backend.schemas import Profile


@pytest.mark.parametrize(
    ("message", "action"),
    [
        ("Can you show me restaurants?", "browse"),
        ("Mera cart dikhao", "view"),
        ("show my past orders", "history"),
        ("change my delivery address", "profile"),
        ("menu R001", "menu"),
        ("show me the menu of Sweet Corner 85", "browse"),
        ("Where is my order?", "track"),
        ("cancel my order", "review_cancel"),
        ("Empty my cart", "review_clear"),
        ("Sign me out", "logout"),
        ("How can I reset my password?", "private"),
        ("help me order", "help"),
        ("How are you doing?", None),
        ("show me spicy food under ₹300", None),
        ("do not cancel my order", None),
    ],
)
def test_command(message, action):
    assert site.command(message)[0] == action


def test_profile_requests_only_propose_edits():
    assert site.command("Change my city to Pune") == ("profile", {"city": "Pune"})
    assert site.command("Set my default budget to ₹2,400") == (
        "profile",
        {"budget": 2400},
    )
    assert site.command("Set my diet to Jain") == ("profile", {"diet": "jain"})
    assert site.command("Add groundnut allergy") == ("profile", {"add": "peanut"})
    assert site.command("Set my budget to ₹700 for this order") == (None, {})


@pytest.fixture
def user():
    assert database().url.host in {"localhost", "127.0.0.1"}
    return auth.lookup(
        auth.register(Profile(city="Bengaluru", diet="veg", allergens=[], budget=2500))
    )


def test_profile_update_rejects_stale_draft_and_old_approval(user):
    uid = user["id"]
    commerce.edit(uid, "D2114")
    consent = commerce.preview(uid)
    updated = Profile(**dict(user["profile"], budget=250))
    auth.replace_profile(updated, user, user["revision"])
    assert not orders.place(uid, consent.confirmation_id).ok
    assert commerce.view(uid).cart.total == 272 and not commerce.preview(uid).ok
    with pytest.raises(HTTPException) as exc:
        auth.replace_profile(Profile(**user["profile"]), user, user["revision"])
    assert exc.value.status_code == 409


def test_review_is_bound_to_target_and_version(user, monkeypatch):
    from datetime import timedelta

    uid = user["id"]
    version = genie.modify(uid, 0, review=["cancel", "first"], pause=True)
    assert genie.consume_review(uid, version, ["cancel", "second"]) is None
    assert genie.consume_review(uid, version, ["clear", 0]) is None
    assert genie.consume_review(uid, version, ["cancel", "first"]) == version + 1
    assert genie.consume_review(uid, version, ["cancel", "first"]) is None
    version = genie.modify(uid, version + 1, review=["clear", 0], pause=True)
    clock = commerce.now
    monkeypatch.setattr(commerce, "now", lambda db: clock(db) + timedelta(minutes=6))
    assert genie.consume_review(uid, version, ["clear", 0]) is None


def test_model_can_open_views_but_cannot_dispatch_mutations(user, monkeypatch):
    from backend import interpreter

    uid = user["id"]
    monkeypatch.setattr(interpreter, "configure", lambda: [1, 2, 3, 4])
    for proposed, expected in [
        ("history", "history"),
        ("cancel", "help"),
        ("confirm", "help"),
        ("clear", "help"),
    ]:
        parsed = interpreter.basic("dosa").model_copy(
            update={"action": "site", "query": proposed}
        )
        monkeypatch.setattr(interpreter, "interpret", lambda *args, res=parsed: res)
        events = []
        req = genie.Turn(text="What did I get last time?", revision=0, version=0)
        asyncio.run(
            genie.turn(uid, req, None, lambda event, out=events, **d: out.append(d))
        )
        assert events[-1]["kind_name"] == expected
        assert not orders.history(uid)


def test_cart_references_and_clear_review(user):
    uid = user["id"]
    commerce.edit(uid, "D0001")
    before = commerce.edit(uid, "D0005").cart
    choices = [{"id": "D0009"}, {"id": "D0005"}]
    assert (
        site.cart_command("add the second one", before, choices)["dish_id"] == "D0005"
    )
    assert site.cart_command("add the third one", before, choices) == {}
    assert site.cart_command("remove D0005", before, choices)["operation"] == "remove"
    assert site.cart_command("add 2 D0001", before, choices)["quantity"] == 2
    assert site.cart_command("remove it", before, choices) == {}
    old = commerce.preview(uid)
    ws = genie.read(uid)
    events = []
    req = genie.Turn(
        text="clear my cart", revision=before.revision, version=ws["version"]
    )
    asyncio.run(
        genie.turn(uid, req, None, lambda event, **data: events.append((event, data)))
    )
    assert events == [("panel", {"kind_name": "clear"})]
    assert not orders.place(uid, old.confirmation_id).ok
    assert commerce.view(uid).cart == before
    assert not commerce.edit(uid, "D0001", operation="clear").ok
    assert not commerce.edit(
        uid, "D0001", operation="clear", expected_revision=before.revision - 1
    ).ok
    assert commerce.edit(
        uid, "D0001", operation="clear", expected_revision=before.revision
    ).ok
    assert not commerce.view(uid).cart.items
