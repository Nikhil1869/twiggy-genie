from datetime import datetime
from secrets import token_urlsafe
from uuid import uuid4

from sqlalchemy import select

from backend.commerce import current_cart, invalidate, locked, now, snapshot
from backend.database import carts, database, orders
from backend.schemas import Order, OrderResult

STAGES = (
    (0, "PLACED"),
    (10, "ACCEPTED"),
    (25, "PREPARING"),
    (60, "OUT_FOR_DELIVERY"),
    (120, "DELIVERED"),
)


def describe(row, at):
    age = (at - row["placed_at"]).total_seconds()
    status = (
        "CANCELLED"
        if row["cancelled_at"]
        else next((name for sec, name in reversed(STAGES) if age >= sec), "PLACED")
    )
    cart = row["snapshot"]["cart"]
    return Order(
        order_id=row["id"],
        status=status,
        placed_at=row["placed_at"].isoformat(),
        total=cart["total"],
        items=cart["items"],
        eta_minutes=cart["eta_minutes"],
        cancellable=status not in ("CANCELLED", "DELIVERED"),
    )


def result(order, message):
    return OrderResult(
        ok=True,
        order=order,
        status=order.status,
        order_id=order.order_id,
        message=message,
    )


def fail(code, message):
    return OrderResult(ok=False, code=code, message=message)


def place(uid, confirmation_id, second_confirmation_id=None):
    with locked(uid) as (db, user, row, state):
        old = (
            db.execute(
                select(orders).where(
                    orders.c.user_id == uid, orders.c.confirmation_id == confirmation_id
                )
            )
            .mappings()
            .first()
        )
        if old:
            return result(
                describe(old, now(db)), "Order already placed. No duplicate created."
            )
        pending = state.get("pending")
        if not pending or confirmation_id != pending["id"]:
            return fail("invalid_confirmation", "Preview the current cart first.")
        cart = current_cart(db, user, row, state)
        at = now(db)
        if datetime.fromisoformat(pending["expires"]) <= at:
            invalidate(state)
            return fail("expired", "Preview expired. Refresh preview.")
        if (
            cart.issue
            or not cart.items
            or snapshot(user, state, cart) != pending["snapshot"]
        ):
            invalidate(state)
            return fail("stale", cart.issue or "Details changed. Refresh preview.")
        if cart.total > 2000:
            if "challenge" not in pending:
                pending["challenge"] = token_urlsafe(24)
                pending["first_at"] = at.isoformat()
                state["version"] += 1
            if second_confirmation_id != pending["challenge"]:
                return OrderResult(
                    ok=False,
                    code="second_confirmation_required",
                    requires_extra_confirmation=True,
                    message=f"₹{cart.total} exceeds ₹2,000. Ask for a separate second confirmation.",
                    second_confirmation_id=pending["challenge"],
                )
        record = {
            "id": str(uuid4()),
            "user_id": uid,
            "confirmation_id": confirmation_id,
            "placed_at": at,
            "cancelled_at": None,
            "snapshot": {
                **pending["snapshot"],
                "first_at": pending.get("first_at", at.isoformat()),
                "second_at": at.isoformat() if cart.total > 2000 else None,
            },
        }
        db.execute(orders.insert().values(**record))
        db.execute(
            carts.update()
            .where(carts.c.user_id == uid)
            .values(items=[], revision=row["revision"] + 1)
        )
        version = state["version"] + 1
        edits = state.get("edits", [])
        state.clear()
        state.update(version=version, last_order=record["id"], edits=edits)
        return result(describe(record, at), "Order placed.")


def track(uid, order_id, cancel=False):
    with database().begin() as db:
        stmt = select(orders).where(orders.c.user_id == uid, orders.c.id == order_id)
        row = db.execute(stmt.with_for_update() if cancel else stmt).mappings().first()
        if not row:
            return fail("not_found", "Order unavailable.")
        at = now(db)
        order = describe(row, at)
        if cancel:
            if order.status == "DELIVERED":
                return fail("delivered", "Delivered orders cannot be cancelled.")
            if order.cancellable:
                db.execute(
                    orders.update()
                    .where(orders.c.id == order_id)
                    .values(cancelled_at=at)
                )
                order = describe(dict(row, cancelled_at=at), at)
            return result(order, "Cancellation confirmed.")
        return result(order, "Simulated delivery: " + order.status)


def history(uid):
    with database().connect() as db:
        at = now(db)
        return [
            describe(r, at)
            for r in db.execute(
                select(orders)
                .where(orders.c.user_id == uid)
                .order_by(orders.c.placed_at.desc())
                .limit(20)
            ).mappings()
        ]
