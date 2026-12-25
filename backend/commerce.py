"""Serialize a customer's writes and validate the whole proposed cart under lock."""

from contextlib import contextmanager
from datetime import timedelta
from secrets import token_urlsafe

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert

from backend.catalogue import location, travel
from backend.constraints import combine, conflict, effective, over_budget
from backend.database import carts, checkouts, database, dishes, restaurants, users
from backend.schemas import Cart, CartResult, Limits, Line, Preview

TTL = 300


def now(db):
    return db.scalar(select(func.clock_timestamp()))


def read_state(db, uid):
    return db.scalar(select(checkouts.c.state).where(checkouts.c.user_id == uid)) or {}


@contextmanager
def locked(uid):
    with database().begin() as db:
        user = (
            db.execute(select(users).where(users.c.id == uid).with_for_update())
            .mappings()
            .one()
        )
        row = (
            db.execute(select(carts).where(carts.c.user_id == uid).with_for_update())
            .mappings()
            .one()
        )
        state = read_state(db, uid)
        yield db, user, row, state
        db.execute(
            insert(checkouts)
            .values(user_id=uid, state=state)
            .on_conflict_do_update(index_elements=["user_id"], set_={"state": state})
        )


def invalidate(state):
    state.pop("pending", None)
    state.pop("retry", None)
    state.pop("review", None)
    state["version"] = state.get("version", 0) + 1


def tighten(state, limits):
    if limits:
        state["limits"] = combine(
            Limits(**state.get("limits", {})), limits
        ).model_dump()


def build(db, user, state, items, revision):
    limits = effective(user, state)
    lines = []
    issue = None
    basis = "coordinates" if user["profile"]["lat"] is not None else "city_mean"
    if items:
        ids = [i["id"] for i in items]
        stores = restaurants.c
        rows = {
            r["id"]: r
            for r in db.execute(
                select(
                    dishes,
                    stores.name.label("restaurant_name"),
                    stores.is_open,
                    stores.lat,
                    stores.lng,
                    stores.city,
                )
                .join(restaurants)
                .where(dishes.c.id.in_(ids))
                .with_for_update(read=True)
            ).mappings()
        }
        point = location(db, user["profile"])
        for item in items:
            d = rows.get(item["id"])
            if not d:
                issue = issue or "Dish unavailable."
                continue
            if d["city"] != user["profile"]["city"]:
                issue = issue or "Restaurant is outside your delivery city."
            if not d["is_open"]:
                issue = issue or "Restaurant is closed."
            if lines and lines[0].restaurant_id != d["restaurant_id"]:
                issue = issue or "Choose dishes from one restaurant per order."
            issue = issue or conflict(d, limits)
            minutes = travel(point, d)
            q = item["quantity"]
            lines.append(
                Line(
                    **d,
                    travel_minutes=minutes,
                    eta_minutes=d["prep_minutes"] + minutes,
                    quantity=q,
                    subtotal=d["price"] * q,
                )
            )
    total = sum(x.subtotal for x in lines)
    eta = max((x.eta_minutes for x in lines), default=0)
    issue = issue or over_budget(total, limits)
    if limits.max_eta and eta > limits.max_eta:
        issue = issue or f"Estimated arrival is later than {limits.max_eta} minutes."
    return Cart(
        items=lines,
        revision=revision,
        total=total,
        eta_minutes=eta,
        location_basis=basis,
        budget=limits.budget,
        exclusive=limits.exclusive,
        diet=limits.diet,
        max_eta=limits.max_eta,
        issue=issue,
    )


def current_cart(db, user, row, state):
    return build(db, user, state, row["items"], row["revision"])


def view(uid):
    with locked(uid) as (db, user, row, state):
        cart = current_cart(db, user, row, state)
        return CartResult(ok=True, message=cart.issue or "Cart retrieved.", cart=cart)


def edit(
    uid,
    dish_id,
    quantity=1,
    operation="add",
    replace_dish_id=None,
    expected_revision=None,
    constraints=None,
    request_id=None,
    expected_version=None,
):
    with locked(uid) as (db, user, row, state):

        def reject(code, msg):
            return CartResult(
                ok=False,
                code=code,
                message=msg,
                cart=current_cart(db, user, row, state),
            )

        if request_id and request_id in state.get("edits", []):
            return reject("duplicate", "This edit was already applied.")
        if (expected_revision is not None and expected_revision != row["revision"]) or (
            expected_version is not None and expected_version != state.get("version", 0)
        ):
            return reject("stale", "Cart changed. Review the latest cart.")
        invalidate(state)
        tighten(state, constraints)
        quantities = {i["id"]: i["quantity"] for i in row["items"]}
        if (
            operation in ("set", "remove", "replace", "clear")
            and dish_id not in quantities
        ):
            return reject("missing", "That line is no longer in your cart.")
        if operation == "clear":
            if expected_revision is None:
                return reject("stale", "Review the current cart before clearing it.")
            quantities.clear()
            for key in (
                "references",
                "limits",
                "choices",
                "excluded",
                "last_query",
                "approved_budget",
                "budget_revision",
                "previous",
            ):
                state.pop(key, None)
        elif operation == "remove":
            del quantities[dish_id]
        elif operation == "replace":
            if not replace_dish_id or replace_dish_id == dish_id:
                return reject("invalid", "Select a different replacement.")
            original = quantities.pop(dish_id)
            quantities[replace_dish_id] = quantities.get(replace_dish_id, 0) + original
        elif (
            operation in ("add", "set")
            and type(quantity) is int
            and 1 <= quantity <= 100
        ):
            quantities[dish_id] = (
                quantities.get(dish_id, 0) if operation == "add" else 0
            ) + quantity
        else:
            return reject(
                "invalid", "Provide a valid action and quantity from 1 to 100."
            )
        if len(quantities) > 25 or any(n > 100 for n in quantities.values()):
            return reject("invalid", "Maximum 25 lines and 100 units per dish.")
        proposed = [{"id": k, "quantity": v} for k, v in quantities.items()]
        cart = build(db, user, state, proposed, row["revision"] + 1)
        if cart.issue and operation != "remove":
            return reject("blocked", cart.issue)
        db.execute(
            carts.update()
            .where(carts.c.user_id == uid)
            .values(items=proposed, revision=cart.revision)
        )
        if request_id:
            state["edits"] = (state.get("edits", []) + [request_id])[-64:]
        return CartResult(ok=True, message="Cart updated.", cart=cart)


def snapshot(user, state, cart):
    return {
        "cart": cart.model_dump(),
        "profile_revision": user["revision"],
        "limits": effective(user, state).model_dump(),
        "profile": user["profile"],
    }


def changes(previous, cart):
    if not previous:
        return ["First preview"]
    before = {x["id"]: x["quantity"] for x in previous["items"]}
    after = {x.id: x.quantity for x in cart.items}
    diff = [
        f"{k} ×{before.get(k, 0)} → ×{after.get(k, 0)}"
        for k in sorted(before.keys() | after.keys())
        if before.get(k) != after.get(k)
    ]
    if previous["total"] != cart.total:
        diff.append(f"₹{previous['total']} → ₹{cart.total}")
    if previous["budget"] != cart.budget or previous["exclusive"] != cart.exclusive:
        diff.append("Order limit changed")
    return diff or ["Same items and total"]


def preview(uid, expected_revision=None, expected_version=None):
    with locked(uid) as (db, user, row, state):
        cart = current_cart(db, user, row, state)
        if (expected_revision is not None and cart.revision != expected_revision) or (
            expected_version is not None and expected_version != state.get("version", 0)
        ):
            return Preview(
                ok=False,
                message="Cart changed. Please review again.",
                code="stale",
                cart=cart,
            )
        invalidate(state)
        if cart.issue or not cart.items:
            return Preview(
                ok=False,
                message=cart.issue or "Your cart is empty.",
                code="blocked",
                cart=cart,
            )
        delta = changes(state.get("previous"), cart)
        state["previous"] = cart.model_dump()
        expires = (now(db) + timedelta(seconds=TTL)).isoformat()
        cid = token_urlsafe(24)
        state["pending"] = {
            "id": cid,
            "snapshot": snapshot(user, state, cart),
            "expires": expires,
            "changes": delta,
        }
        return Preview(
            ok=True,
            cart=cart,
            message="Review the exact cart before confirming.",
            confirmation_id=cid,
            expires_at=expires,
            requires_extra_confirmation=cart.total > 2000,
            changes=delta,
        )
