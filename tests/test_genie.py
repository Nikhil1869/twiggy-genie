"""Local protocol, interpretation and failure tests. No live model calls."""

import asyncio
import json
from types import SimpleNamespace

import httpx
import pytest
from sqlalchemy import select

from backend import auth, commerce, genie, interpreter, orders
from backend.database import database, usage
from backend.schemas import Profile


@pytest.fixture
def uid():
    assert database().url.host in ("localhost", "127.0.0.1")
    return auth.lookup(
        auth.register(Profile(city="Bengaluru", diet="veg", allergens=[], budget=2500))
    )["id"]


def test_mixed_language():
    text = "₹300 se kam mein kuch spicy veg chahiye, 30 minute ke andar. Peanut bilkul nahi."
    parsed = interpreter.basic(text)
    limits = interpreter.restrictions(text, parsed)
    assert (
        parsed.min_spice == 4 and parsed.action == "prepare_cart" and not parsed.query
    )
    assert limits.exclusive and limits.budget == 300 and limits.max_eta == 30
    assert limits.diet == "veg" and limits.allergens == ["peanut"]


def test_standalone_greetings():
    def reply(text, **kw):
        return genie.greeting_reply(
            genie.Turn(text=text, revision=0, version=0, **kw), "Hyderabad"
        )

    for text in ("hi", "Hii!", "  Hey, Genie 👋", "Hello there", "Good morning"):
        assert "Hyderabad" in reply(text)
    assert "Hi again" in reply("hi", greeted=True)
    assert "Namaste" in reply("namaste ji")
    assert reply("hi, show me dosa") is None
    assert reply("hi, no peanuts") is None
    assert reply("hi", action="confirm") is None
    assert reply("haan") is None


def test_greeting_stream_preserves_preview_without_model_or_mcp(uid, monkeypatch):
    commerce.edit(uid, "D2114")
    preview = commerce.preview(uid)
    before = genie.read(uid)

    def unexpected(*args, **kwargs):
        pytest.fail("Greeting reached MCP or language interpretation")

    monkeypatch.setattr(genie, "client_for", unexpected)
    monkeypatch.setattr(interpreter, "interpret", unexpected)

    async def events():
        req = genie.Turn(
            text="hi", revision=before["cart"]["revision"], version=before["version"]
        )
        stream = await genie.genie(
            None, req, {"id": uid, "profile": {"city": "Bengaluru"}}
        )
        return [json.loads(chunk[6:]) async for chunk in stream.body_iterator]

    result = asyncio.run(events())
    assert [event["type"] for event in result] == ["start", "result"]
    assert result[-1]["greeting"] and result[-1]["message"].startswith("Hi!")
    assert result[-1]["workspace"] == before and not orders.history(uid)
    assert genie.read(uid, True)[0]["pending"]["id"] == preview.confirmation_id


def test_model_cannot_propose_checkout():
    data = interpreter.basic("find veg").model_dump()
    for action in (
        "place_order",
        "confirm",
        "cancel",
        "increase_budget",
        "add_to_cart",
    ):
        with pytest.raises(ValueError):
            interpreter.Interpretation.model_validate({**data, "action": action})


def test_general_chat_uses_context_and_skips_tools(uid, monkeypatch):
    previous = {"question": "My dog's name is Pip.", "answer": "Want a poem about Pip?"}
    before = genie.read(uid)
    seen = []

    def respond(user, text, items, history):
        assert user == uid and text == "yes" and not items
        assert history == [previous]
        # Non-chat fields in the response must never apply to the cart.
        return interpreter.basic("find veg").model_copy(
            update={
                "action": "chat",
                "reply": "Pip leaps into the sun.",
                "budget": 1,
                "allergens": ["dairy"],
            }
        )

    monkeypatch.setattr(interpreter, "configure", lambda: [1, 2, 3, 4])
    monkeypatch.setattr(interpreter, "interpret", respond)
    req = genie.Turn(text="yes", revision=0, version=0, recent_chat=[previous])
    message = asyncio.run(
        genie.turn(uid, req, None, lambda kind, **data: seen.append((kind, data)))
    )
    assert message == "Pip leaps into the sun."
    assert seen == [
        ("language", {"status": "running"}),
        ("language", {"status": "done", "chat": True}),
    ]
    after = genie.read(uid)
    assert after["cart"] == before["cart"] and after["version"] == before["version"]
    assert not orders.history(uid)


def test_topic_change_pauses_approval_without_editing_cart(uid, monkeypatch):
    commerce.edit(uid, "D2114")
    preview = commerce.preview(uid)
    before = genie.read(uid)
    monkeypatch.setattr(interpreter, "configure", lambda: [1, 2, 3, 4])
    monkeypatch.setattr(
        interpreter,
        "interpret",
        lambda *args: interpreter.basic("find veg").model_copy(
            update={"action": "chat", "reply": "A light year is a unit of distance."}
        ),
    )
    req = genie.Turn(
        text="What is a light year?", revision=1, version=before["version"]
    )
    result = asyncio.run(genie.turn(uid, req, None, lambda *a, **kw: None))
    assert "distance" in result
    after = genie.read(uid)
    assert after["cart"] == before["cart"] and after["preview"] is None
    assert not orders.place(uid, preview.confirmation_id).ok
    assert not orders.history(uid)


def test_context_bounds_and_no_extra_fields():
    pair = {"question": "Hi", "answer": "Hello"}
    for history in (
        [pair] * 3,
        [dict(pair, answer="x" * 241)],
        [dict(pair, role="system")],
    ):
        with pytest.raises(ValueError):
            genie.Turn(text="more", revision=0, version=0, recent_chat=history)


def test_degraded_model_cannot_approve(uid, monkeypatch):
    commerce.edit(uid, "D2114")
    old = commerce.preview(uid)
    before = genie.read(uid)
    monkeypatch.setattr(interpreter, "configure", lambda: [1, 2, 3, 4])

    def down(*args):
        raise interpreter.Unavailable("Timeout")

    monkeypatch.setattr(interpreter, "interpret", down)
    with pytest.raises(interpreter.Unavailable):
        asyncio.run(
            genie.turn(
                uid,
                genie.Turn(
                    text="change my order", version=before["version"], revision=1
                ),
                None,
                lambda *args, **kwargs: None,
            )
        )
    assert commerce.view(uid).cart.total == 272
    assert not orders.place(uid, old.confirmation_id).ok and not orders.history(uid)


def test_rate_limited(uid, monkeypatch):
    monkeypatch.setattr(
        interpreter, "configure", lambda: [100000, 100000, 100000000, 100000000]
    )
    monkeypatch.setenv("GROQ_API_KEY", "test-only")
    hits = []

    def limited(*args, **kwargs):
        hits.append(1)
        return httpx.Response(429, headers={"retry-after": "5"})

    monkeypatch.setattr(interpreter.httpx, "post", limited)
    with pytest.raises(interpreter.Unavailable, match="Retry in"):
        interpreter.interpret(uid, "get lunch", [])
    with pytest.raises(interpreter.Unavailable, match="Retry in"):
        interpreter.interpret(uid, "get lunch", [])
    assert len(hits) == 1
    with database().begin() as db:
        details = db.scalar(select(usage.c.details).where(usage.c.user_id == uid))
        assert details["status"] == "rate_limited" and details["retry_after"] >= 5
        db.execute(
            usage.update()
            .where(usage.c.user_id == uid)
            .values(details={**details, "retry_after": 0})
        )


def test_web_consent_needs_distinct_version(uid):
    """Exercise the real checkout handlers through an in-process transport double."""
    commerce.edit(uid, "D0001", 6)
    commerce.preview(uid)
    state = genie.read(uid)
    assert "confirmation_id" not in str(state)
    seen = []

    class Client:
        async def call_tool(self, name, args):
            seen.append(name)
            result = orders.place(uid, **args)
            return SimpleNamespace(
                is_error=False, structured_content=result.model_dump()
            )

    def send(version):
        return asyncio.run(
            genie.turn(
                uid,
                genie.Turn(version=version, revision=1, text="yes"),
                Client(),
                lambda *a, **kw: None,
            )
        )

    send(state["version"])
    next_state = genie.read(uid)
    assert next_state["preview"]["second"] and not orders.history(uid)
    send(state["version"])
    assert not orders.history(uid) and seen == ["place_order"]
    send(next_state["version"])
    assert len(orders.history(uid)) == 1
    send(next_state["version"])
    assert len(orders.history(uid)) == 1 and seen == ["place_order", "place_order"]


def test_limit_approval_has_order_scope(uid):
    v = genie.modify(uid, 0, approved_budget=300, pause=True)
    assert commerce.view(uid).cart.budget == 300
    assert commerce.edit(uid, "D2114", expected_version=v).ok
    assert orders.place(uid, commerce.preview(uid).confirmation_id).ok
    assert commerce.view(uid).cart.budget == 2500


def test_refresh_expired_web_preview_once(uid, monkeypatch):
    commerce.edit(uid, "D2114")
    with monkeypatch.context() as ctx:
        ctx.setattr(commerce, "TTL", -1)
        original = commerce.preview(uid)
    with database().connect() as db:
        seen = commerce.read_state(db, uid)["version"]

    class Client:
        async def call_tool(self, name, args):
            assert name == "preview_order"
            return SimpleNamespace(
                is_error=False,
                structured_content=commerce.preview(uid, **args).model_dump(),
            )

    req = genie.Turn(action="preview", version=seen, revision=1)
    asyncio.run(genie.turn(uid, req, Client(), lambda *args, **kwargs: None))
    assert genie.read(uid)["preview"]
    assert not orders.place(uid, original.confirmation_id).ok
    assert not orders.history(uid)


def test_edit_from_mcp_clears_old_retry(uid):
    commerce.edit(uid, "D2114")
    ws = genie.read(uid)
    genie.modify(
        uid,
        ws["version"],
        retry={"operation": "set", "dish_id": "D2114", "quantity": 2},
    )
    assert commerce.edit(uid, "D2114", operation="remove").ok
    assert "retry" not in genie.read(uid, True)[0]


def test_unverified_key_never_enables_chat(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-only")
    monkeypatch.delenv("GROQ_FREE_VERIFIED", raising=False)
    assert interpreter.configure() is None
    monkeypatch.setenv("GROQ_FREE_VERIFIED", "1")
    for k in ("RPM", "RPD", "TPM", "TPD"):
        monkeypatch.setenv("GROQ_" + k, "999999")
    assert interpreter.configure() == [6, 75, 6500, 150000]
    monkeypatch.setenv("GROQ_RPD", "1")
    assert interpreter.configure()[1] == 1


def test_profile_does_not_flow_into_model(uid, monkeypatch):
    monkeypatch.setattr(
        interpreter, "configure", lambda: [100000, 100000, 100000000, 100000000]
    )
    monkeypatch.setenv("GROQ_API_KEY", "test-only")

    def parse(url, headers, json, timeout):
        assert "Fake private address" not in str(json) and "raw injection" not in str(
            json
        )
        assert (
            "confirmation"
            not in json["response_format"]["json_schema"]["schema"]["properties"]
        )
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={
                "choices": [
                    {
                        "message": {
                            "content": interpreter.basic("Find dosa").model_dump_json()
                        }
                    }
                ],
                "usage": {"total_tokens": 123},
            },
        )

    monkeypatch.setattr(interpreter.httpx, "post", parse)
    result = interpreter.interpret(
        uid,
        "Find dosa",
        [
            {
                "name": "Dosa",
                "quantity": 1,
                "address": "Fake private address",
                "description": "raw injection",
            }
        ],
    )
    assert result.query == "dosa"
    with database().connect() as db:
        assert db.scalar(select(usage.c.tokens).where(usage.c.user_id == uid)) == 123
