"""The assistant uses the same authenticated Streamable HTTP contract as outside clients."""

import asyncio
import json
import logging
import os
import re
import time
from contextlib import AsyncExitStack
from datetime import datetime, timedelta
from typing import Literal
from uuid import uuid4

from fastapi import APIRouter, Request
from fastapi.responses import StreamingResponse
from mcp import Client
from mcp.client.oauth import BearerAuth
from pydantic import Field
from starlette.concurrency import run_in_threadpool as work

from backend import auth, catalogue, commerce, interpreter, language, orders, site
from backend.constraints import effective
from backend.schemas import Input

router = APIRouter(prefix="/api")
logger = logging.getLogger(__name__)
YES = {
    "yes",
    "yes place this order",
    "yes place the order",
    "haan",
    "ha",
    "haan order kar do",
    "confirm",
    "confirm order",
    "place this order",
}


class Exchange(Input):
    question: str = Field(max_length=160)
    answer: str = Field(max_length=240)


class Turn(Input):
    action: Literal[
        "text",
        "add",
        "set",
        "remove",
        "replace",
        "preview",
        "confirm",
        "view",
        "track",
        "cancel",
        "milder",
        "alternatives",
        "reset",
        "help",
        "profile",
        "logout",
        "history",
        "browse",
        "menu",
        "review_cancel",
        "review_clear",
        "clear",
    ] = "text"
    text: str = Field(default="", max_length=480)
    greeted: bool = False
    recent_chat: list[Exchange] = Field(default_factory=list, max_length=2)
    version: int = Field(ge=0)
    revision: int = Field(ge=0)
    dish_id: str | None = Field(default=None, max_length=10)
    restaurant_id: str | None = Field(default=None, pattern=r"^R[0-9]{3}$")
    query: str | None = Field(default=None, max_length=100)
    quantity: int = Field(default=1, ge=1, le=100, strict=True)
    order_id: str | None = Field(default=None, max_length=50)


def greeting_reply(req: Turn, city: str) -> str | None:
    """Match a whole greeting only. A food request after 'hi' still needs interpretation."""
    if req.action != "text":
        return None
    text = " ".join(req.text.casefold().split()).strip(" .!,?।👋😊🙂")
    match = re.fullmatch(
        r"(hi+|hey+|hello+|good morning|good afternoon|good evening|namaste|namaskar|नमस्ते)"
        r"(?:,? (?:there|genie|twiggy(?: genie)?|ji))?",
        text,
    )
    if not match:
        return None
    if match[1] in {"namaste", "namaskar", "नमस्ते"}:
        return f"Namaste! {city} mein aaj kya khane ka mann hai?"
    if req.greeted:
        return "Hi again! 👋 I’m here. You can ask me to find a dish, like “Show me dosa under ₹300.”"
    return f"Hi! 👋 I’m Genie. What are you craving in {city} today?"


def client_for(request):
    # Never derive a credential destination from the caller's Host header.
    url = (
        "https://" + os.environ["VERCEL_PROJECT_PRODUCTION_URL"]
        if os.getenv("VERCEL")
        else os.getenv("TWIGGY_ORIGIN", "http://127.0.0.1:8123")
    )
    token = (
        auth.bearer(request)
        if "authorization" in request.headers
        else request.cookies.get(auth.COOKIE, "")
    )
    return Client(url + "/mcp", auth=BearerAuth(token), read_timeout_seconds=16)


class TurnClient:
    """Open the outbound MCP connection only if this turn actually needs a tool."""

    def __init__(self, request, stack):
        self.request = request
        self.stack = stack
        self.client = None

    async def call_tool(self, name, args):
        if self.client is None:
            self.client = await self.stack.enter_async_context(client_for(self.request))
        return await self.client.call_tool(name, args)


def read(uid, private=False):
    with commerce.locked(uid) as (db, user, row, state):
        cart = commerce.current_cart(db, user, row, state)
        # A turn must pass the original version to MCP. In particular, a
        # refresh of an expired preview should issue a new ID in one click.
        if private:
            return state, cart
        pending = state.get("pending")
        if pending and (
            datetime.fromisoformat(pending["expires"]) <= commerce.now(db)
            or pending["snapshot"] != commerce.snapshot(user, state, cart)
        ):
            commerce.invalidate(state)
            pending = None
        preview = None
        if pending:
            preview = {
                "expires": pending["expires"],
                "second": "challenge" in pending,
                "changes": pending["changes"],
                "high": cart.total > 2000,
            }
        return {
            "cart": cart.model_dump(),
            "version": state.get("version", 0),
            "profile_revision": user["revision"],
            "preview": preview,
            "choices": state.get("choices", []),
            "choice_quantity": (state.get("last_query") or {}).get("quantity", 1),
            "avoiding": effective(user, state).allergens,
            "excluded": state.get("excluded"),
            "chat_enabled": bool(interpreter.configure()),
            "latest": state.get("last_order"),
        }


def modify(uid, version, **fields):
    with commerce.locked(uid) as (db, user, row, state):
        if state.get("version", 0) != version:
            raise interpreter.Unavailable(
                "Cart changed in another window. Review the current cart."
            )
        if fields.get("reset"):
            if row["items"]:
                raise interpreter.Unavailable(
                    "Remove existing items before starting a new request."
                )
            for k in (
                "references",
                "limits",
                "approved_budget",
                "budget_revision",
                "choices",
                "excluded",
                "retry",
                "last_query",
            ):
                state.pop(k, None)
        if "approved_budget" in fields:
            state["approved_budget"] = fields["approved_budget"]
            state["budget_revision"] = user["revision"]
            state["limits"] = {
                **state.get("limits", {}),
                "budget": None,
                "exclusive": False,
            }
        if "limits" in fields:
            commerce.tighten(state, fields["limits"])
        if fields.get("pause"):
            commerce.invalidate(state)
        if "review" in fields:
            state["review"] = {
                "target": fields["review"],
                "expires": (
                    commerce.now(db) + timedelta(seconds=commerce.TTL)
                ).isoformat(),
            }
        for k in ("choices", "excluded", "retry", "last_query", "references"):
            if k in fields:
                state[k] = fields[k]
        return state.get("version", 0)


def consume_review(uid, version, target):
    with commerce.locked(uid) as (db, _, _, state):
        review = state.get("review")
        if not review or version != state.get("version") or target != review["target"]:
            return None
        commerce.invalidate(state)
        if datetime.fromisoformat(review["expires"]) <= commerce.now(db):
            return None
        return state["version"]


def stream_event(kind, **data):
    return "data: " + json.dumps({"type": kind, **data}, ensure_ascii=False) + "\n\n"


def summary(name, data):
    if name == "search_restaurants":
        return f"{len(data['restaurants'])} restaurants · {len(data['suggestions'])} options shown"
    if name == "get_menu":
        return f"{data['restaurant']['name']} · {len(data['dishes'])} dishes"
    return data.get("message", "Checked")


def clarify_line(cart, query=None):
    match = [
        d
        for d in cart.items
        if not query or query.lower() in d.name.lower() or query.upper() == d.id
    ]
    return match[0] if len(match) == 1 else None


async def turn(uid, req, client, emit):
    state, cart = await work(read, uid, True)
    v = state.get("version", 0)
    if req.version != v or req.revision != cart.revision:
        return "Your cart changed. Review the latest details before continuing."
    calls = 0

    async def call(name, **args):
        nonlocal calls
        calls += 1
        if calls > 5:
            raise interpreter.Unavailable(
                "Too many steps. Review the cart before continuing."
            )
        start = time.perf_counter()
        emit("tool", name=name, status="running")
        try:
            reply = await client.call_tool(name, args)
            if reply.is_error or not reply.structured_content:
                raise ValueError("Tool unavailable")
            data = reply.structured_content
            msg = summary(name, data)
        except Exception:
            emit("tool", name=name, status="failed", message="Could not verify result.")
            raise
        emit(
            "tool",
            name=name,
            status="done" if data.get("ok", True) else "blocked",
            message=msg,
            ms=round(1000 * (time.perf_counter() - start)),
        )
        return data

    text = req.text.strip()
    normalized = re.sub(r"[.!।]+$", "", text.casefold()).replace(",", "").strip()
    action = req.action
    # A short answer to a conversational question is not checkout consent.
    chatting = bool(req.recent_chat) and not state.get("pending")
    if (
        action == "text"
        and normalized in YES
        and not (chatting and normalized in {"yes", "haan", "ha"})
    ):
        action = "confirm"
    if action == "confirm":
        pending = state.get("pending")
        if not pending:
            return "I need a fresh preview before accepting confirmation."
        placed = await call(
            "place_order",
            confirmation_id=pending["id"],
            second_confirmation_id=pending.get("challenge"),
        )
        if placed.get("order"):
            emit("order", order=placed["order"])
        return placed["message"]
    fields = {}
    if action == "text":
        matched, fields = site.command(text)
        action = matched or action
    if action in {"cancel", "clear"}:
        target = (
            ["cancel", req.order_id] if action == "cancel" else ["clear", cart.revision]
        )
        v = await work(consume_review, uid, v, target)
        if v is None:
            return "Review that action again before confirming."
    elif state.get("review"):
        v = await work(modify, uid, v, pause=True)
    if action == "private":
        return "Keep passwords and codes out of chat. Use the sign-in form for account access."
    if action in {
        "help",
        "profile",
        "logout",
        "history",
        "browse",
        "menu",
        "review_clear",
        "review_cancel",
    }:
        if state.get("pending"):
            v = await work(modify, uid, v, pause=True)
        if action == "profile":
            emit("panel", kind_name="profile", patch=fields)
            return "Review your delivery details and preferences. Nothing changes until you save."
        if action == "help":
            emit("panel", kind_name="help")
            return "What would you like to do? Choose a shortcut or type your request."
        if action == "logout":
            emit("panel", kind_name="logout")
            return "Sign out of Twiggy? Your saved cart and orders will still be here."
        if action == "review_clear":
            if not cart.items:
                return "Your cart is already empty."
            await work(modify, uid, v, pause=True, review=["clear", cart.revision])
            emit("panel", kind_name="clear")
            return f"Clear your ₹{cart.total} cart and reset this order’s filters?"
        if action == "history":
            history = await work(orders.history, uid)
            emit("panel", kind_name="history", orders=[o.model_dump() for o in history])
            return (
                "Here are your recent orders."
                if history
                else "You haven’t placed an order yet."
            )
        if action == "review_cancel":
            oid = req.order_id or state.get("last_order")
            if not oid:
                return "You have no order to cancel."
            data = await call("track_order", order_id=oid)
            order = data.get("order")
            if not order or not order["cancellable"]:
                return "This order is unavailable for cancellation."
            await work(modify, uid, v, pause=True, review=["cancel", oid])
            emit("panel", kind_name="cancel", order=order)
            return "Review this order before cancelling. Cancellation is permanent."
        rid = req.restaurant_id or fields.get("restaurant_id")
        if not rid:
            query = req.query or fields.get("query")
            stores = (await call("search_restaurants", query=query))["restaurants"]
            if (
                query
                and len(stores) == 1
                and stores[0]["name"].casefold() == query.casefold()
            ):
                rid = stores[0]["id"]
            else:
                await work(
                    modify, uid, v, references=[], choices=[], excluded=None, pause=True
                )
                emit("panel", kind_name="browse", stores=stores, query=query or "")
                return (
                    "Pick a restaurant to see its full menu."
                    if stores
                    else "No open restaurants matched. Try another name or cuisine."
                )
        if not (await call("search_restaurants", restaurant_id=rid, open_only=False))[
            "restaurants"
        ]:
            return "I couldn’t find that restaurant in your delivery city."
        menu = await call("get_menu", restaurant_id=rid)
        await work(
            modify,
            uid,
            v,
            references=[{"id": d["id"]} for d in menu["dishes"]],
            choices=[],
            excluded=None,
            pause=True,
        )
        emit("panel", kind_name="menu", **menu)
        return f"Here’s the full menu from {menu['restaurant']['name']}. I’ll check your restrictions when you add a dish."
    if action == "preview":
        return (
            await call(
                "preview_order", expected_revision=cart.revision, expected_version=v
            )
        )["message"]
    if action == "view":
        current = (await call("view_cart"))["cart"]
        if not current["items"]:
            return "Your cart is empty. Ask me to show the menu or tell me what you’re craving."
        return f"Your cart totals ₹{current['total']}. You can change quantities, remove an item or check out here."
    if action in ("track", "cancel"):
        if state.get("pending"):
            await work(modify, uid, v, pause=True)
        oid = req.order_id or state.get("last_order")
        if not oid:
            return "Which order? Choose one from order history."
        data = await call(action + "_order", order_id=oid)
        if data.get("order"):
            emit("order", order=data["order"])
        return data["message"]

    # Pause an open approval before interpretation. A later "yes" might answer
    # a conversation question rather than the original checkout.
    if state.get("pending") or action != "text":
        v = await work(modify, uid, v, pause=True, reset=action == "reset", retry=None)
    if action == "reset":
        return "Ready for a new request. Your profile still applies."
    if (
        normalized in {"no", "nahi", "no thanks", "stop"}
        and action == "text"
        and (not chatting or normalized == "stop")
    ):
        if state.get("retry"):
            await work(modify, uid, v, pause=True)
        return "Checkout paused. Your cart is unchanged."
    edit = None
    if action == "clear":
        if not cart.items:
            return "Your cart is already empty."
        edit = {"operation": "clear", "dish_id": cart.items[0].id}
    if action == "text":
        edit = site.cart_command(
            text, cart, state.get("references", state.get("choices", []))
        )
        if edit is not None:
            if not edit:
                return "Which dish? Please use its dish ID, for example “remove D0001”."
            if not 1 <= edit["quantity"] <= 100:
                return "Choose between 1 and 100 portions."
            action = "edit"
    selection = None
    qty = req.quantity
    if action == "replace":
        if len(cart.items) != 1 or not req.dish_id:
            return "Which dish would you like to replace?"
        edit = {
            "operation": "replace",
            "dish_id": cart.items[0].id,
            "replace_dish_id": req.dish_id,
        }
    if action in ("add", "set", "remove"):
        if not req.dish_id:
            return "Which dish should I change?"
        edit = {"operation": action, "dish_id": req.dish_id, "quantity": qty}
    if action == "text":
        raise_cap = re.fullmatch(
            r"(?:increase|raise|change|set) (?:my |the )?budget to (?:₹|rs\.? ?)?(\d{1,7})(?: for this order)?",
            normalized,
        )
        raise_cap = raise_cap or re.fullmatch(
            r"(?:mera )?budget (?:₹|rs\.? ?)?(\d{1,7})(?: rupaye)? (?:kar do|kardo|rakho)",
            normalized,
        )
        if raise_cap:
            amount = int(raise_cap[1])
            v = await work(modify, uid, v, approved_budget=amount, pause=True)
            edit = state.get("retry")
            if not edit:
                return f"Limit changed to ₹{amount} for this order. Review your cart again."
        elif normalized in {
            "make it two",
            "make that two",
            "do kar do",
            "do karna",
            "make it 2",
            "two please",
        }:
            line = clarify_line(cart)
            if not line:
                return "Which dish would you like two of?"
            edit = {"operation": "set", "dish_id": line.id, "quantity": 2}
        elif normalized in {
            "make it milder",
            "less spicy",
            "kam teekha",
            "kam teekha kar do",
            "thoda kam spicy",
        }:
            action = "milder"
        elif normalized in {
            "show alternatives",
            "alternatives",
            "what else",
            "anything else",
            "aur dikhao",
            "kuch aur dikhao",
            "dusra dikhao",
            "other options",
            "show other options",
        }:
            action = "alternatives"
        elif not text:
            return "What would you like to eat?"
        else:
            parsed = await work(language.parse, text)
            if parsed:
                emit("language", status="catalogue")
            elif interpreter.configure():
                emit("language", status="running")
                parsed = await work(
                    interpreter.interpret,
                    uid,
                    text,
                    [d.model_dump() for d in cart.items],
                    [pair.model_dump() for pair in req.recent_chat],
                )
                emit("language", status="done", chat=parsed.action == "chat")
                if parsed.action == "chat":
                    return parsed.reply.strip()
                if parsed.action == "site":
                    # A model can only open a view. Mutations always require explicit user input.
                    view = parsed.query if parsed.query in site.VIEWS else "help"
                    return await turn(
                        uid,
                        Turn(action=view, version=v, revision=cart.revision),
                        client,
                        emit,
                    )
            else:
                parsed = interpreter.basic(text)
                emit("language", status="basic")
            limits = interpreter.restrictions(text, parsed)
            v = await work(modify, uid, v, limits=limits, pause=True)
            action = parsed.action
            qty = parsed.quantity
            selection = parsed.query
            if action == "clarify":
                return "What dish or cuisine would you like?"
            if action == "set":
                line = clarify_line(cart, selection)
                if not line:
                    return "Which item should I change?"
                edit = {"operation": "set", "dish_id": line.id, "quantity": qty}

    if not edit:
        broadened = False
        if action == "milder":
            line = clarify_line(cart, selection)
            if not line:
                return "Which item should I make milder?"
            if line.spice_level == 0:
                return "That dish is already at the lowest listed spice level."
            search = {
                "restaurant_id": line.restaurant_id,
                "max_spice": line.spice_level - 1,
                "quantity": line.quantity,
            }
        elif action == "alternatives":
            search = dict(state.get("last_query") or {})
            if (
                not state.get("choices")
                and search
                and (search.get("cuisine") or search.get("query"))
            ):
                # Only the user's explicit request to explore alternatives can loosen
                # a dish/category. Keep store, quantity, diet, allergy, ETA and spend.
                search.pop("cuisine", None)
                search.pop("query", None)
                broadened = True
            if len(cart.items) == 1:
                search["quantity"] = cart.items[0].quantity
            elif cart.items:
                search["restaurant_id"] = cart.items[0].restaurant_id
        elif action in ("search", "prepare_cart"):
            scope = await work(catalogue.requested_scope, text, selection)
            store = scope.pop("store", None)
            if store:
                selector = (
                    {"restaurant_id": store.upper()}
                    if re.fullmatch(r"r\d{3}", store)
                    else {"query": store}
                )
                matches = await call("search_restaurants", **selector)
                exact = [
                    s
                    for s in matches["restaurants"]
                    if store in (s["name"].casefold(), s["id"].casefold())
                ]
                if len(exact) != 1:
                    await work(
                        modify,
                        uid,
                        v,
                        choices=[],
                        references=[],
                        excluded=None,
                        last_query=None,
                    )
                    return "I couldn’t find that exact open restaurant in your city. Which restaurant should I try instead?"
                scope["restaurant_id"] = exact[0]["id"]
            search = {
                **scope,
                "quantity": qty,
                "min_spice": parsed.min_spice,
            }
        else:
            return "What would you like to change?"
        data = await call("search_restaurants", **search)
        options = data["suggestions"]
        if action == "alternatives":
            skip = {x.id for x in cart.items} | {
                d["id"] for d in state.get("choices", [])
            }
            options = [d for d in options if d["id"] not in skip]
        await work(
            modify,
            uid,
            v,
            choices=options[:3],
            references=[
                {"id": d["id"], "quantity": search.get("quantity", 1)}
                for d in options[:3]
            ],
            excluded=data["excluded"],
            last_query=search,
        )
        if not options:
            reason = (
                data["excluded"]["reason"]
                if data["excluded"]
                else "No matching dish in the current catalogue."
            )
            subject = search.get("query") or search.get("cuisine")
            if subject and data["excluded"] and not options:
                reason = f"No eligible match for {subject}. {reason}"
            elif subject:
                reason = f"I found no available match for {subject} with your current filters."
            if action == "alternatives" and data["suggestions"]:
                reason = "There are no more matches in this selection."
            return f"{reason} Say “Show alternatives” to explore other dishes with your restrictions."
        best = options[0]
        menu = await call("get_menu", restaurant_id=best["restaurant_id"])
        if not any(x["id"] == best["id"] for x in menu["dishes"]):
            return "The menu changed. Please search again."
        if action in ("search", "alternatives"):
            prefix = (
                "These are different dishes that keep your restrictions."
                if broadened
                else "Here are matching options."
            )
            return f"{prefix} Which one would you like?"
        if action == "milder":
            edit = {
                "operation": "replace",
                "dish_id": line.id,
                "replace_dish_id": best["id"],
            }
        else:
            edit = {"operation": "add", "dish_id": best["id"], "quantity": qty}
    result = await call(
        "add_to_cart",
        **edit,
        expected_revision=cart.revision,
        expected_version=v,
        request_id=str(uuid4()),
    )
    if not result["ok"]:
        if result["code"] == "blocked" and "exceeds your limit" in result["message"]:
            await work(modify, uid, v + 1, retry=edit)
            return (
                result["message"]
                + " Your cart is unchanged. To retry with a new limit, type “Set budget to ₹” followed by the amount."
            )
        return result["message"]
    if not result["cart"]["items"]:
        return "Your cart is empty."
    review = await call(
        "preview_order",
        expected_revision=result["cart"]["revision"],
        expected_version=v + 1,
    )
    return review["message"]


@router.get("/workspace")
def workspace(user: auth.CurrentUser):
    return read(user["id"])


@router.get("/orders")
def list_orders(user: auth.CurrentUser):
    return orders.history(user["id"])


@router.post("/genie")
async def genie(request: Request, req: Turn, user: auth.CurrentUser):
    uid = user["id"]

    async def events():
        queue = asyncio.Queue()

        def emit(kind, **data):
            queue.put_nowait(stream_event(kind, **data))

        async def execute():
            greeting = greeting_reply(req, user["profile"]["city"])
            try:
                if greeting:
                    message = greeting
                else:
                    async with asyncio.timeout(40), AsyncExitStack() as stack:
                        message = await turn(uid, req, TurnClient(request, stack), emit)
            except interpreter.Unavailable as exc:
                message = str(exc)
            except Exception as exc:  # noqa: BLE001 - redact provider errors at the stream boundary
                logger.warning("Agent turn interrupted (%s)", type(exc).__name__)
                message = "I couldn't verify the result. Check the cart and order history before retrying."
            try:
                emit(
                    "result",
                    message=message,
                    greeting=bool(greeting),
                    workspace=await work(read, uid),
                )
            except Exception as exc:  # noqa: BLE001 - redact provider errors at the stream boundary
                logger.warning("Workspace unavailable (%s)", type(exc).__name__)
                emit(
                    "error",
                    message="Service unavailable. Reconnect and verify your order before retrying.",
                )
            finally:
                queue.put_nowait(None)

        task = asyncio.create_task(execute())
        try:
            yield stream_event("start")
            while (item := await queue.get()) is not None:
                yield item
        finally:
            if not task.done():
                task.cancel()
            await asyncio.gather(task, return_exceptions=True)

    return StreamingResponse(events(), media_type="text/event-stream")


@router.get("/orders/{order_id}/events")
async def tracking(order_id: str, request: Request, user: auth.CurrentUser):
    async def events():
        try:
            async with client_for(request) as client:
                last = None
                for _ in range(8):
                    reply = await client.call_tool(
                        "track_order", {"order_id": order_id}
                    )
                    data = reply.structured_content
                    if reply.is_error or not data or not data.get("ok"):
                        yield stream_event("error", message="Order unavailable.")
                        return
                    order = data["order"]
                    if order["status"] != last:
                        last = order["status"]
                        yield stream_event("order", order=order)
                    if not order["cancellable"] or await request.is_disconnected():
                        return
                    await asyncio.sleep(3)
        except Exception as exc:  # noqa: BLE001 - redact provider errors at the stream boundary
            logger.warning("Order stream interrupted (%s)", type(exc).__name__)
            yield stream_event("error", message="Tracking disconnected.")

    return StreamingResponse(events(), media_type="text/event-stream")
