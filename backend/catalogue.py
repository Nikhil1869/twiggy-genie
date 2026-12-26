"""Shared, read-only commerce queries. Prices in v1 are whole rupees."""

import math
import re
from collections import defaultdict

from sqlalchemy import func, select

from backend.constraints import combine, conflict, effective, over_budget
from backend.database import checkouts, database, dishes, restaurants
from backend.schemas import Dish, Matches, Menu, Restaurant, Results, Suggestion


def requested_scope(text, query):
    """Preserve explicit store and category constraints even if interpretation lost them."""
    source = " ".join(text.casefold().split())
    store = re.search(
        r"\bfrom\s+(?:the\s+)?([^,;.!?]+?)(?=\s+(?:under|below|for|with|without|please|and)\b|[,;.!?]|$)",
        source,
    )
    selected = (query or "").casefold().strip()
    with database().connect() as conn:
        categories = conn.scalars(select(restaurants.c.cuisine).distinct()).all()
    filters = {}
    if store:
        name = store[1].strip()
        filters["store"] = name
        # Store names can contain food words. Match cuisine only outside the name.
        source = source[: store.start()] + source[store.end() :]
        if selected == name or selected in name:
            query = None
    for category in sorted(categories, key=len, reverse=True):
        stem = category.casefold().removesuffix("s")
        if re.search(r"\b" + re.escape(stem) + r"s?\b", source):
            filters["cuisine"] = category
            if selected in {
                stem,
                category.casefold(),
                stem + " food",
                stem + " cuisine",
            }:
                query = None
            break
    filters["query"] = query
    return filters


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
    user=None,
    constraints=None,
    min_spice=None,
    max_spice=None,
    restaurant_id=None,
    quantity=1,
):
    r, d = restaurants.c, dishes.c
    stores = select(restaurants).where(r.city == profile["city"])
    if open_only:
        stores = stores.where(r.is_open)
    if restaurant_id:
        stores = stores.where(r.id == restaurant_id)
    if cuisine:
        stores = stores.where(func.lower(r.cuisine) == cuisine.strip().lower())
    if min_rating is not None:
        stores = stores.where(r.rating >= min_rating)
    with database().connect() as conn:
        point = location(conn, profile)
        rows = {s["id"]: s for s in conn.execute(stores).mappings()}
        minutes = {k: travel(point, s) for k, s in rows.items()}
        matches = defaultdict(list)
        suggestions, excluded = [], []
        if user:
            state = (
                conn.scalar(
                    select(checkouts.c.state).where(checkouts.c.user_id == user["id"])
                )
                or {}
            )
            limits = effective(user, state)
            if constraints:
                limits = combine(limits, constraints)
        candidates = (
            select(dishes)
            if user
            else select(d.restaurant_id, d.name, d.price, d.prep_minutes)
        ).where(d.restaurant_id.in_(rows.keys()))
        if veg is not None:
            candidates = candidates.where(
                (d.veg_type == "veg") if veg else (d.veg_type != "veg")
            )
        if max_price is not None:
            candidates = candidates.where(d.price <= max_price)
        if min_spice is not None:
            candidates = candidates.where(d.spice_level >= min_spice)
        if max_spice is not None:
            candidates = candidates.where(d.spice_level <= max_spice)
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
            if user and rows[key]["is_open"]:
                eta = dish["prep_minutes"] + minutes[key]
                if limits.max_eta and eta > limits.max_eta:
                    continue
                reason = conflict(dish, limits) or over_budget(
                    dish["price"] * quantity, limits
                )
                option = Suggestion(
                    **dish,
                    restaurant_name=rows[key]["name"],
                    eta_minutes=eta,
                    travel_minutes=minutes[key],
                    reason=reason,
                )
                (excluded if reason else suggestions).append(option)
    result = [summarize(rows[k], minutes[k], v) for k, v in matches.items()]
    if user:
        preferred = profile.get("preferred_cuisine")
        spice = profile.get("preferred_spice")
        suggestions.sort(
            key=lambda x: (
                bool(preferred and rows[x.restaurant_id]["cuisine"] != preferred),
                abs(x.spice_level - spice)
                if spice is not None and min_spice is None and max_spice is None
                else 0,
                -x.rating,
                x.eta_minutes,
                x.price,
                x.id,
            )
        )
        excluded.sort(
            key=lambda x: ("allergen" not in x.reason, x.travel_minutes, x.price, x.id)
        )
        return Matches(
            restaurants=sorted(result, key=lambda s: (-s.rating, s.id)),
            location_basis=point[2],
            suggestions=suggestions[:6],
            excluded=excluded[0] if excluded else None,
        )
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
