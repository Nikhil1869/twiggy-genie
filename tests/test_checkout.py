from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from uuid import uuid4

import pytest
from sqlalchemy import func, select

from backend import auth
from backend import commerce as c
from backend import orders as service
from backend.database import database, orders, users
from backend.schemas import Limits, Profile


@pytest.fixture(autouse=True)
def local():
    assert database().url.host in ("localhost", "127.0.0.1")


def fresh(**kwargs):
    p = Profile(
        **{
            "city": "Bengaluru",
            "diet": "veg",
            "allergens": [],
            "budget": 2500,
            **kwargs,
        }
    )
    return auth.lookup(auth.register(p))["id"]


def fill(uid, quantities):
    for key, n in zip(("D0001", "D0005", "D0009"), quantities, strict=True):
        assert c.edit(uid, key, n).ok
    return c.preview(uid)


def count(uid):
    with database().connect() as db:
        return db.scalar(
            select(func.count()).select_from(orders).where(orders.c.user_id == uid)
        )


@pytest.mark.parametrize(
    "q,total", [((3, 1, 3), 1999), ((2, 3, 2), 2000), ((1, 5, 1), 2001)]
)
def test_thresholds(q, total):
    u = fresh()
    p = fill(u, q)
    assert (
        p.ok
        and p.cart.total == total
        and p.requires_extra_confirmation == (total > 2000)
    )
    first = service.place(u, p.confirmation_id)
    if total > 2000:
        assert not first.ok and count(u) == 0 and first.second_confirmation_id
        retry = service.place(u, p.confirmation_id)
        assert (
            not retry.ok
            and retry.second_confirmation_id == first.second_confirmation_id
        )
        assert not service.place(u, p.confirmation_id, "wrong").ok
        assert count(u) == 0
        first = service.place(u, p.confirmation_id, retry.second_confirmation_id)
    assert first.ok and first.order.total == total and count(u) == 1
    assert not c.view(u).cart.items


def test_racing_placement_and_stale_cart():
    u = fresh()
    assert c.edit(u, "D2114").ok
    p = c.preview(u)
    with ThreadPoolExecutor(2) as workers:
        result = list(
            workers.map(lambda _: service.place(u, p.confirmation_id), range(2))
        )
    assert result[0].order_id == result[1].order_id and count(u) == 1
    with ThreadPoolExecutor(2) as workers:
        edits = list(
            workers.map(lambda k: c.edit(u, k, expected_revision=2), ["D2114", "D2101"])
        )
    assert sum(x.ok for x in edits) == 1
    assert len(c.view(u).cart.items) == 1
    assert service.place(u, p.confirmation_id).order_id == result[0].order_id
    assert len(c.view(u).cart.items) == 1


def test_ownership_and_lifecycle():
    a, b = fresh(), fresh()
    c.edit(a, "D2114")
    pid = c.preview(a).confirmation_id
    assert not service.place(b, pid).ok
    oid = service.place(a, pid).order_id
    assert not service.track(b, oid).ok and not service.track(b, oid, True).ok
    assert service.track(a, oid, True).status == "CANCELLED"
    with database().begin() as db:
        db.execute(
            orders.update()
            .where(orders.c.id == oid)
            .values(placed_at=func.now() - timedelta(seconds=200))
        )
    assert service.track(a, oid).status == "CANCELLED"
    assert service.track(a, oid, True).status == "CANCELLED"


def test_simulation():
    u = fresh()
    c.edit(u, "D0001")
    oid = service.place(u, c.preview(u).confirmation_id).order_id
    for seconds, expected in service.STAGES:
        with database().begin() as db:
            db.execute(
                orders.update()
                .where(orders.c.id == oid)
                .values(placed_at=func.now() - timedelta(seconds=seconds))
            )
        assert service.track(u, oid).status == expected
    assert not service.track(u, oid, True).ok


def test_guarded_swap_and_replay():
    u = fresh(allergens=["moongfali"])
    before = c.edit(u, "D2114", 2, request_id="once").cart
    assert not c.edit(u, "D2114", 2, request_id="once").ok
    assert not c.edit(u, "D2114", operation="replace", replace_dish_id="D2103").ok
    assert c.view(u).cart == before
    after = c.edit(u, "D2114", operation="replace", replace_dish_id="D2101").cart
    assert [(x.id, x.quantity) for x in after.items] == [("D2101", 2)]
    assert not c.edit(u, "D0001").ok
    assert not c.edit(u, "D9999").ok
    assert c.view(u).cart == after


def test_blocked_change_pauses_approval():
    u = fresh(budget=300, allergens=["peanut"])
    before = c.edit(u, "D2114").cart
    old = c.preview(u)
    rejected = c.edit(u, "D2114", 2, operation="set")
    assert not rejected.ok and "544" in rejected.message and rejected.cart == before
    assert not service.place(u, old.confirmation_id).ok


def test_budget_boundaries():
    u = fresh(budget=272)
    assert c.edit(u, "D2114").ok
    assert not c.edit(
        fresh(), "D2114", constraints=Limits(budget=272, exclusive=True)
    ).ok
    assert not c.edit(fresh(budget=200), "D2114", constraints=Limits(budget=900)).ok


def test_diets_closure_and_memory():
    assert not c.edit(fresh(diet="jain"), "D2114").ok
    assert c.edit(fresh(diet="jain"), "D0005").ok
    assert not c.edit(fresh(), "D0305").ok
    assert not c.edit(fresh(city="Pune"), "D2114").ok
    u = fresh()
    assert c.edit(u, "D2114", constraints=Limits(allergens=["groundnuts"])).ok
    assert not c.edit(u, "D2103").ok


def test_diet_matrix():
    from backend.database import dishes, restaurants

    with database().connect() as db:

        def example(kind):
            return db.scalar(
                select(dishes.c.id)
                .join(restaurants)
                .where(
                    restaurants.c.city == "Bengaluru",
                    restaurants.c.is_open,
                    dishes.c.veg_type == kind,
                )
            )

        egg, meat = example("egg"), example("nonveg")
    assert egg and meat
    assert c.edit(fresh(diet="eggetarian"), egg).ok
    assert not c.edit(fresh(diet="veg"), egg).ok
    assert not c.edit(fresh(diet="eggetarian"), meat).ok
    assert not c.edit(fresh(diet="nonveg", allergens=["egg"]), egg).ok


@pytest.mark.parametrize(
    "change", ["quantity", "profile", "expiry", "repreview", "price", "restaurant"]
)
def test_invalid_previews(change):
    u = fresh()
    c.edit(u, "D2114")
    p = c.preview(u)
    assert not service.place(u, str(uuid4())).ok
    try:
        if change == "quantity":
            c.edit(u, "D2114", 2, "set")
        elif change == "profile":
            with database().begin() as db:
                db.execute(
                    users.update()
                    .where(users.c.id == u)
                    .values(
                        revision=2,
                        profile=Profile(
                            city="Bengaluru", diet="jain", allergens=[], address="test"
                        ).model_dump(),
                    )
                )
            assert not c.preview(u).ok
        elif change == "expiry":
            with c.locked(u) as (db, _, _, state):
                state["pending"]["expires"] = (
                    c.now(db) - timedelta(seconds=1)
                ).isoformat()
        elif change == "repreview":
            assert c.preview(u).confirmation_id != p.confirmation_id
        else:
            # Simulate changed snapshot data without modifying the supplied catalogue.
            with c.locked(u) as (_, _, _, state):
                saved = state["pending"]["snapshot"]["cart"]
                if change == "price":
                    saved["total"] = 1
                else:
                    saved["items"][0]["restaurant_name"] = "other"
        assert not service.place(u, p.confirmation_id).ok
        assert count(u) == 0
    finally:
        assert c.view(u).cart.items
