"""Groq interprets language only. Confirmation, price changes and cancellation are never model actions."""

import json
import os
import re
import time
from datetime import timedelta
from typing import Literal

import httpx
from pydantic import BaseModel, ConfigDict
from sqlalchemy import func, select

from backend.commerce import now
from backend.constraints import combine
from backend.database import database, usage
from backend.schemas import Limits

MODEL = "openai/gpt-oss-20b"
PROMPT = """Interpret one English or Hinglish food request. Return only the specified JSON.
search = browse options, compare, ask for suggestions, or a bare dish name.
order = prepare a matching cart for review. A direct food request ("chahiye", "mangao", "get me")
is an order even when the user specifies only preferences and leaves the dish open.
If the user asks for options ("dikhao", "batao", "show me") use search instead.
set = change quantity, milder = replace with a less spicy item in the same restaurant,
clarify = vague, conflicting, unsupported or multiple distinct requests.
Never place orders, approve, cancel or change a budget upward. Never assume consent.
query contains only the English dish, cuisine, or exact restaurant name without count or adjectives, or null when open-ended.
For set/milder, query refers to the existing item, null if unspecified.
Use null for unspecified diet, budget in rupees, spice minimum (spicy=4), ETA minutes. Quantity defaults to 1.
Use exclusive for under, below, se kam. Allergens are the exclusions, such as peanut, dairy, soy, gluten, shellfish, tree_nut or egg. Never invent restrictions. Do not treat a dietary preference as a dish name."""


class Interpretation(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)
    action: Literal["search", "order", "set", "milder", "clarify"]
    query: str | None
    quantity: int
    diet: Literal["veg", "nonveg", "eggetarian", "jain"] | None
    allergens: list[str]
    budget: float | None
    exclusive: bool
    max_eta: int | None
    min_spice: int | None


class Unavailable(Exception):
    pass


def configure():
    # Disabled unless the operator explicitly verifies a free organization and its limits.
    if not os.getenv("GROQ_API_KEY") or os.getenv("GROQ_FREE_VERIFIED") != "1":
        return None
    return [
        min(default, int(os.environ.get("GROQ_" + k, default)))
        for k, default in zip(
            ("RPM", "RPD", "TPM", "TPD"), (6, 75, 6500, 150000), strict=True
        )
    ]


def reserve(uid, config):
    rpm, rpd, tpm, tpd = config
    with database().begin() as db:
        db.execute(select(func.pg_advisory_xact_lock(63290812)))
        at = now(db)
        events = (
            db.execute(select(usage).where(usage.c.started_at > at - timedelta(days=1)))
            .mappings()
            .all()
        )
        minute = [r for r in events if at - r["started_at"] < timedelta(minutes=1)]
        for r in events:
            wait = (
                r["details"].get("retry_after", 0)
                - (at - r["started_at"]).total_seconds()
            )
            if wait > 0:
                raise Unavailable(
                    f"Groq is rate limited. Retry in {int(wait) + 1} seconds."
                )
        if (
            len(events) >= rpd
            or len(minute) >= rpm
            or sum(x["tokens"] for x in events) + 2400 > tpd
            or sum(x["tokens"] for x in minute) + 2400 > tpm
            or sum(x["user_id"] == uid for x in events) >= 20
        ):
            raise Unavailable(
                "Chat quota reached. Please try later. Menu and cart controls still work."
            )
        return db.scalar(
            usage.insert()
            .values(
                user_id=uid,
                started_at=at,
                tokens=2400,
                details={"model": MODEL, "status": "reserved"},
            )
            .returning(usage.c.id)
        )


def interpret(uid, text, items):
    settings = configure()
    if not settings:
        raise Unavailable(
            "Groq chat is unavailable. Use the menu or quick actions to continue."
        )
    context = [{"name": i["name"], "count": i["quantity"]} for i in items[:4]]
    payload = {
        "model": MODEL,
        "messages": [
            {"role": "system", "content": PROMPT},
            {
                "role": "user",
                "content": json.dumps(
                    {"cart": context, "request": text}, ensure_ascii=False
                ),
            },
        ],
        "max_completion_tokens": 650,
        "reasoning_effort": "low",
        "temperature": 0,
        "response_format": {
            "type": "json_schema",
            "json_schema": {
                "name": "intent",
                "strict": True,
                "schema": Interpretation.model_json_schema(),
            },
        },
    }
    key = reserve(uid, settings)
    start = time.monotonic()
    details = {"model": MODEL, "status": "error"}
    tokens = 2400
    try:
        res = httpx.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={"Authorization": "Bearer " + os.environ["GROQ_API_KEY"]},
            json=payload,
            timeout=8,
        )
        details["http_status"] = res.status_code
        if res.status_code == 429:
            wait = max(1, int(float(res.headers.get("retry-after", "60"))) + 1)
            details.update(status="rate_limited", retry_after=wait)
            raise Unavailable(f"Groq rate limit reached. Retry in {wait} seconds.")
        res.raise_for_status()
        body = res.json()
        details.update(usage=body.get("usage", {}), model=body.get("model", MODEL))
        tokens = int(details["usage"].get("total_tokens", 2400))
        action = Interpretation.model_validate_json(
            body["choices"][0]["message"]["content"]
        )
        if (
            not 1 <= action.quantity <= 100
            or action.min_spice not in (None, 0, 1, 2, 3, 4, 5)
            or len(action.query or "") > 100
        ):
            raise ValueError("Invalid interpretation")
        details["status"] = "ok"
        return action
    except (httpx.HTTPError, KeyError, TypeError, ValueError, IndexError):
        raise Unavailable(
            "I couldn't verify that request. Please retry or use the menu."
        ) from None
    finally:
        details["latency_ms"] = round(1000 * (time.monotonic() - start))
        with database().begin() as db:
            db.execute(
                usage.update()
                .where(usage.c.id == key)
                .values(tokens=tokens, details=details)
            )


def restrictions(text, action):
    limits = Limits(
        **action.model_dump(
            include={"diet", "allergens", "budget", "exclusive", "max_eta"}
        )
    )
    # Recognizable hard constraints survive a parser omission.
    s = text.casefold()
    diet = None
    if re.search(r"\bjain\b", s):
        diet = "jain"
    elif re.search(
        r"\b(?:veg|vegetarian|shakahari)\b", re.sub(r"non[- ]?veg(?:etarian)?", "", s)
    ):
        diet = "veg"
    elif "eggetarian" in s:
        diet = "eggetarian"
    allergy = []
    for key, words in {
        "peanut": "peanuts?|moongfali|groundnuts?",
        "dairy": "dairy|milk",
        "tree_nut": "tree nuts?",
        "soy": "soy|soya",
        "gluten": "gluten",
        "shellfish": "shellfish",
        "egg": "eggs?",
    }.items():
        if re.search(
            r"\b(?:without|no|avoid|allergic to)\s+(?:"
            + words
            + r")\b|\b(?:"
            + words
            + r")[- ]+(?:free|(?:bilkul )?nahi|allergy)\b",
            s,
        ):
            allergy.append(key)
    cap = re.search(
        r"(?:under|below|less than|up to|upto|at most)\s*₹?\s*(\d+(?:\.\d+)?)|₹?\s*(\d+)\s*se kam",
        s,
    )
    eta = re.search(r"(\d+)\s*(?:min|minute)", s)
    extra = Limits(diet=diet, allergens=allergy, max_eta=int(eta[1]) if eta else None)
    if cap and not re.match(r"\s*min", s[cap.end() :]):
        extra = Limits(
            **{
                **extra.model_dump(),
                "budget": float(cap[1] or cap[2]),
                "exclusive": bool(re.search("under|below|less than|se kam", cap[0])),
            }
        )
    return combine(limits, extra)


def basic(text):
    """Limited catalogue grammar for when no Groq key is configured, never after a failed model call."""
    s = text.casefold().strip(" .!?")
    milder = re.fullmatch(
        r"(?:swap|replace) (?:the )?([\w ]+) (?:for|with) (?:something )?(?:less spicy|milder)",
        s,
    )
    is_order = bool(re.search(r"\b(order|get me|chahiye|mangao|add)\b", s))
    spicy = bool(re.search(r"\b(spicy|teekha|tikha)\b", s))
    q = re.search(r"(?:order|add|get me) (\d{1,2})\b", s)
    query = re.sub(
        r"(?:under|below|less than|up to|upto|at most)\s*₹?\s*\d+|₹?\s*\d+\s*se kam|\d+\s*minutes?(?: ke andar)?",
        " ",
        s,
    )
    query = re.sub(
        r"\b(?:peanuts?|moongfali|groundnuts?|dairy|gluten|soy|egg|shellfish)\s+(?:bilkul )?nahi\b|\b(?:no|without|avoid) (?:peanuts?|dairy|soy|gluten|egg|shellfish)\b",
        " ",
        query,
    )
    query = re.sub(
        r"\b(?:order|find|show|search|for|me|something|please|some|chahiye|kuch|mein|mangao|get|add|spicy|teekha|tikha|veg|vegetarian|jain|eggetarian|food)\b",
        " ",
        query,
    )
    if q:
        query = query.replace(q[1], "", 1)
    query = " ".join(query.replace(",", " ").replace(".", " ").split())
    action = "order" if is_order else "search"
    if milder:
        action, query = "milder", milder[1].strip()
    elif (
        not query
        and not spicy
        and not re.search(r"\b(veg|vegetarian|jain|eggetarian)\b", s)
    ):
        action = "clarify"
    return Interpretation(
        action=action,
        query=query or None,
        quantity=int(q[1]) if q else 1,
        diet=None,
        allergens=[],
        budget=None,
        exclusive=False,
        max_eta=None,
        min_spice=4 if spicy else None,
    )
