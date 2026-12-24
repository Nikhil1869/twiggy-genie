"""Shared, read-only commerce queries. Prices in v1 are whole rupees."""

import math
from collections import defaultdict

from sqlalchemy import func, select

from backend.database import database, dishes, restaurants
from backend.schemas import Dish, Menu, Restaurant, Results


def location(conn, profile):
    if profile.get("lat") is not None:
        return profile["lat"], profile["lng"], "coordinates"
    point = conn.execute(
        select(func.avg(restaurants.c.lat), func.avg(restaurants.c.lng)).where(
            restaurants.c.city == profile["city"]
        )
    ).one()
    if point[0] is None:
        raise ValueError("Catalogue unavailable")
    return *point, "city_mean"


def travel(origin, row):
    x, y, u, v = map(math.radians, (*origin[:2], row["lat"], row["lng"]))
    h = (
        math.sin((x - u) / 2) ** 2
        + math.cos(x) * math.cos(u) * math.sin((y - v) / 2) ** 2
    )
    km = 12742 * math.asin(min(1, math.sqrt(h)))
    return math.ceil(km * 60 / 20)


def summarize(row, minutes, items):
    return Restaurant(
        **row,
        travel_minutes=minutes,
        matches=len(items),
        min_price=min((d["price"] for d in items), default=None),
        fastest_eta=min((d["prep_minutes"] + minutes for d in items), default=None),
    )


def search(
    profile,
    cuisine=None,
    veg=None,
    max_price=None,
    min_rating=None,
    max_eta=None,
    query=None,
    open_only=True,
):
    r, d = restaurants.c, dishes.c
    stores = select(restaurants).where(r.city == profile["city"])
    if open_only:
        stores = stores.where(r.is_open)
    if cuisine:
        stores = stores.where(func.lower(r.cuisine) == cuisine.strip().lower())
    if min_rating is not None:
        stores = stores.where(r.rating >= min_rating)
    with database().connect() as conn:
        point = location(conn, profile)
        rows = {s["id"]: s for s in conn.execute(stores).mappings()}
        minutes = {k: travel(point, s) for k, s in rows.items()}
        matches = defaultdict(list)
        candidates = select(d.restaurant_id, d.name, d.price, d.prep_minutes).where(
            d.restaurant_id.in_(rows.keys())
        )
        if veg is not None:
            candidates = candidates.where(
                (d.veg_type == "veg") if veg else (d.veg_type != "veg")
            )
        if max_price is not None:
            candidates = candidates.where(d.price <= max_price)
        for dish in conn.execute(candidates).mappings():
            key = dish["restaurant_id"]
            if max_eta is not None and dish["prep_minutes"] + minutes[key] > max_eta:
                continue
            if (
                query
                and query.strip().casefold()
                not in (
                    rows[key]["name"] + " " + rows[key]["cuisine"] + " " + dish["name"]
                ).casefold()
            ):
                continue
            matches[key].append(dish)
    result = [summarize(rows[k], minutes[k], v) for k, v in matches.items()]
    return Results(
        restaurants=sorted(result, key=lambda s: (-s.rating, s.id)),
        location_basis=point[2],
    )


def menu(profile, restaurant_id):
    with database().connect() as conn:
        row = (
            conn.execute(
                select(restaurants).where(
                    restaurants.c.id == restaurant_id,
                    restaurants.c.city == profile["city"],
                )
            )
            .mappings()
            .first()
        )
        if not row:
            raise ValueError("Restaurant unavailable in your city")
        point = location(conn, profile)
        minutes = travel(point, row)
        items = (
            conn.execute(
                select(dishes)
                .where(dishes.c.restaurant_id == restaurant_id)
                .order_by(dishes.c.id)
            )
            .mappings()
            .all()
        )
    return Menu(
        restaurant=summarize(row, minutes, items),
        location_basis=point[2],
        dishes=[
            Dish(**d, travel_minutes=minutes, eta_minutes=d["prep_minutes"] + minutes)
            for d in items
        ],
    )
