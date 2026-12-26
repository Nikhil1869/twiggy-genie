"""Recognize fully described catalogue searches. Leave open conversation to Groq."""

import re

from sqlalchemy import func, select

from backend import interpreter
from backend.database import database, dishes, restaurants

COUNTS = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "ek": 1,
    "do": 2,
    "teen": 3,
}
ALLERGY = r"(?:peanuts?|moongfali|groundnuts?|dairy|milk|tree nuts?|soy|soya|gluten|shellfish|eggs?)"


def vocabulary():
    with database().connect() as db:
        names = db.scalars(
            select(func.lower(func.split_part(dishes.c.name, " (", 1))).distinct()
        ).all()
        categories = db.scalars(
            select(func.lower(restaurants.c.cuisine)).distinct()
        ).all()
    return names, categories


def parse(text):
    """Only consume a clause if every token has a known role. No restaurant data is sent to a model."""
    s = " ".join(text.lower().split()).strip(" .!।")
    if (
        not s
        or len(s) > 180
        or re.search(
            r"[?;:‘’\"']|\b(?:from|instead|not|except|but|or|and|ignore|cancel|why|how|what|who|recipe|explain|would|remember)\b",
            s,
        )
    ):
        return None
    # Only accept constraints that the server's independent restrictions parser enforces.
    s = re.sub(
        r"\b(?:under|below|less than|up to|upto|at most)\s*₹?\s*\d+(?:\.\d+)?(?!\d)(?!\s*min)",
        " ",
        s,
    )
    s = re.sub(r"₹?\s*\d+\s*se kam\b", " ", s)
    s = re.sub(
        r"\b(?:that arrives |delivered )?(?:in |within )?\d+\s*min(?:ute)?s?(?: ke andar)?\b",
        " ",
        s,
    )
    s = re.sub(
        r"\b(?:(?:i am |i'm )?allergic to|without|no|avoid)\s+"
        + ALLERGY
        + r"\b|\b"
        + ALLERGY
        + r"[- ]+(?:free|(?:bilkul )?nahi|allergy)\b",
        " ",
        s,
    )
    s = " ".join(s.replace(",", " ").split())
    request = bool(
        re.match(r"^(order|add|get me|bring me|i want|send me)\b", s)
        or s.endswith((" chahiye", " mangao"))
    )
    browse = bool(re.search(r"\b(?:show|find|search|options|suggest|dikhao)\b", s))
    s = re.sub(
        r"^(?:please )?(?:order|add|get me|bring me|i want|send me|show(?: me)?|find|search(?: for)?|suggest|mujhe)\s+",
        "",
        s,
    )
    s = re.sub(
        r"\b(?:please|dikhao|chahiye|mangao|options|i am|something|some|a|an|kuch)\b",
        " ",
        s,
    )
    s = " ".join(s.split())
    count = r"(\d{1,3}|" + "|".join(COUNTS) + ")"
    amount = re.search(r"\s+for " + count + r"$", s) or re.match(
        "^" + count + r"\s+", s
    )
    qty = 1
    if amount:
        unit = amount[1]
        qty = int(unit) if unit.isdigit() else COUNTS[unit]
        if not 1 <= qty <= 100:
            return None
        s = (s[: amount.start()] + s[amount.end() :]).strip()
    spicy = bool(re.search(r"\b(?:spicy|teekha|tikha)\b", s))
    diet = bool(re.search(r"\b(?:veg|vegetarian|jain|eggetarian|shakahari)\b", s))
    s = re.sub(
        r"\b(?:spicy|teekha|tikha|vegetarian|jain|eggetarian|shakahari|food|breakfast|lunch|dinner|meal|cuisine)\b",
        " ",
        s,
    )
    s = " ".join(s.split())
    if s == "veg":
        s = ""
    if not s and not (spicy or diet):
        return None
    if s:
        if not re.fullmatch(r"[a-z ]+", s):
            return None
        names, categories = vocabulary()
        if s in categories or s + "s" in categories:
            s = ""
        else:

            def known(q):
                return bool(
                    q and any((" " + q + " ") in (" " + name + " ") for name in names)
                )

            if not known(s) and s.startswith("veg "):
                s = s[4:]
            if not known(s) and s.endswith("s"):
                s = s[:-1]
            if not known(s):
                return None
    return interpreter.Interpretation(
        action="prepare_cart" if request and not browse else "search",
        query=s or None,
        reply=None,
        quantity=qty,
        budget=None,
        exclusive=False,
        diet=None,
        allergens=[],
        min_spice=4 if spicy else None,
        max_eta=None,
    )
