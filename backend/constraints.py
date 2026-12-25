"""Combine persistent restrictions. All compared monetary amounts are integer paise."""

from decimal import Decimal

from backend.schemas import Limits

DIETS = ("nonveg", "eggetarian", "veg", "jain")


def ceiling(limits):
    if limits.budget is None:
        return None
    return int(Decimal(str(limits.budget)) * 100) - int(limits.exclusive)


def combine(left: Limits, right: Limits):
    diet = max([v for v in (left.diet, right.diet) if v], key=DIETS.index, default=None)
    cap = min(
        (v for v in (left, right) if v.budget is not None),
        key=ceiling,
        default=Limits(),
    )
    return Limits(
        diet=diet,
        allergens=sorted(set(left.allergens + right.allergens)),
        budget=cap.budget,
        exclusive=cap.exclusive,
        max_eta=min(
            (n for n in (left.max_eta, right.max_eta) if n is not None), default=None
        ),
    )


def effective(user, state):
    p = user["profile"]
    cap = p["budget"]
    if state.get("budget_revision") == user["revision"]:
        cap = state["approved_budget"]
    return combine(
        Limits(diet=p["diet"], allergens=p["allergens"], budget=cap),
        Limits(**state.get("limits", {})),
    )


def conflict(d, limits):
    if limits.diet == "jain" and not (d["jain_friendly"] and d["veg_type"] == "veg"):
        return "This dish is not marked Jain-friendly."
    if limits.diet == "veg" and d["veg_type"] != "veg":
        return "This dish conflicts with your vegetarian diet."
    if limits.diet == "eggetarian" and d["veg_type"] == "nonveg":
        return "This dish conflicts with your eggetarian diet."
    bad = set(limits.allergens).intersection(d["allergens"])
    if bad:
        return "Declared allergen conflict: " + ", ".join(sorted(bad)) + "."
    return None


def over_budget(total, limits):
    cap = ceiling(limits)
    if cap is not None and total * 100 > cap:
        rule = "under" if limits.exclusive else "at most"
        return f"₹{total} exceeds your limit of {rule} ₹{limits.budget:g}."
    return None
