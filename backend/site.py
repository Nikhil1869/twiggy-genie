"""Local commands that need verified account data, selection or a review card."""

import re
from typing import get_args

from backend.schemas import CITIES, Cuisine, Profile

VIEWS = frozenset({"help", "profile", "history", "browse", "view", "track"})


def command(text):
    s = " ".join(text.casefold().split()).strip(" .!?।")
    s = re.sub(
        r"^(?:(?:please|hey genie|genie|can you|could you|i want to|i'd like to|mujhe)[, ]+)+",
        "",
        s,
    )
    s = re.sub(r"\s+(please|kar do|dikhao|dikha do|batao)$", "", s)
    s = (
        re.sub(
            r"^(?:show|open|see|check|view|list|browse|find|get|display|what is|what's)(?: me)? (?:the |my |all )?",
            "",
            s,
        )
        if re.fullmatch(
            r"(?:show|open|see|check|view|list|browse|find|get|display|what is|what's)(?: me)? (?:the |my |all )?(?:help|options|orders?|order history|past orders|previous orders|cart|basket|bag|menus?|restaurants?|open restaurants|profile|preferences|order status|account|delivery details|saved address)",
            s,
        )
        else s
    )
    if s in {
        "help",
        "help me order",
        "what can you do",
        "how do i order",
        "how to order",
        "what can i do here",
        "options",
        "commands",
        "site controls",
        "help me order food",
    }:
        return "help", {}
    if s in {"logout", "log out", "sign out", "sign me out", "log me out", "signout"}:
        return "logout", {}
    if s in {
        "orders",
        "my orders",
        "order history",
        "my order history",
        "previous orders",
        "past orders",
        "mere orders",
        "my past orders",
        "my previous orders",
        "order list",
    }:
        return "history", {}
    if s in {
        "order",
        "order food",
        "order something",
        "start order",
        "start an order",
        "food order",
        "help me order something",
    }:
        return "browse", {}
    if s in {
        "my order",
        "track",
        "order status",
        "track order",
        "track my order",
        "where is my order",
        "where's my order",
        "mera order kahan hai",
        "order track",
        "track delivery",
        "delivery status",
        "my order status",
    }:
        return "track", {}
    if s in {
        "cancel order",
        "cancel my order",
        "cancel this order",
        "cancel last order",
        "cancel my last order",
        "cancel my latest order",
        "order cancel",
        "mera order cancel",
        "cancel the order",
    }:
        return "review_cancel", {}
    if s in {
        "clear cart",
        "clear my cart",
        "empty cart",
        "empty my cart",
        "remove everything",
        "remove all items",
        "cart khali",
        "clear the cart",
        "empty the cart",
    }:
        return "review_clear", {}
    if s in {
        "cart",
        "my cart",
        "basket",
        "bag",
        "mera cart",
        "what's in my cart",
        "what is in my cart",
        "view my cart",
        "cart total",
        "my basket",
    }:
        return "view", {}
    if s in {
        "checkout",
        "check out",
        "review order",
        "review my order",
        "preview",
        "preview order",
        "preview my order",
        "proceed to checkout",
        "place order",
        "go to checkout",
    }:
        return "preview", {}
    if s in {
        "menu",
        "menus",
        "open restaurants",
        "restaurants",
        "restaurant",
        "browse",
        "restaurant list",
        "restaurants near me",
        "show restaurants near me",
        "browse food",
        "food menu",
        "menu please",
        "nearby restaurants",
        "show nearby restaurants",
    }:
        return "browse", {}
    match = re.fullmatch(
        r"(?:(?:open|show|view|see|get|browse)(?: me)? )?(?:(?:the )?menu (?:of |for |at )?)?(r\d{3})(?: menu)?",
        s,
    )
    if match:
        return "menu", {"restaurant_id": match[1].upper()}
    match = re.fullmatch(
        r"(?:(?:open|show|view|get)(?: me)? )?(?:the )?menu (?:of |for |at )?(.+)", s
    )
    if match:
        return "browse", {"query": match[1]}
    if re.search(r"\b(?:password|otp|passcode|api key)\b", s):
        return "private", {}
    if s in {
        "what do you remember",
        "my preferences",
        "meri pasand",
        "remember my preferences",
    }:
        return "profile", {}
    if s in {
        "forget my taste preferences",
        "forget my preferences",
        "reset taste preferences",
    }:
        return "profile", {"preferred_spice": None, "preferred_cuisine": None}
    taste = re.fullmatch(
        r"(?:remember (?:that )?i (?:like|prefer)|i prefer|(?:set|change) my favourite cuisine to|mera favourite cuisine) (.+)",
        s,
    )
    if taste:
        value = taste[1].removesuffix(" food").removesuffix(" hai").title()
        if value in get_args(Cuisine):
            return "profile", {"preferred_cuisine": value}
        return "profile", {}
    spice = re.fullmatch(
        r"(?:remember |set |change )?(?:my )?(?:preferred )?spice(?: level)? (?:to )?([0-5])(?:/5)?",
        s,
    )
    if spice:
        return "profile", {"preferred_spice": int(spice[1])}
    if (
        s
        in {
            "account",
            "location",
            "city",
            "diet",
            "allergens",
            "allergies",
            "delivery address",
        }
        or re.search(
            r"\b(?:address|profile|preferences|allergy list|my allergies|my allergens|my diet|my city|default budget|saved budget|delivery location|delivery details|my account|mera account|meri profile)\b",
            s,
        )
        or re.match(
            r"^(?:set|save|edit|switch|change|update|add|remove) (?:my )?(?:city|diet|allergens?|allergies|allergy|location)\b|^(?:deliver to|i moved to) |^(?:add|remove) .+ (?:allergy|allergies|allergens)$|^switch to (?:bengaluru|mumbai|delhi|hyderabad|chennai|pune)$",
            s,
        )
    ):
        patch = {}
        city = next(
            (name for name in CITIES if re.search(r"\b" + name.lower() + r"\b", s)),
            None,
        )
        if city and re.search(r"\b(city|location|switch|moved|deliver to)\b", s):
            patch["city"] = city
        diet = re.search(
            r"\b(non[ -]?veg(?:etarian)?|veg(?:etarian)?|jain|eggetarian)\b", s
        )
        if diet and "diet" in s:
            patch["diet"] = {"vegetarian": "veg", "nonvegetarian": "nonveg"}.get(
                re.sub("[ -]", "", diet[1]), re.sub("[ -]", "", diet[1])
            )
        budget = re.search(
            r"(?:default|saved) budget (?:to |is |of )?(?:₹|rs\.? ?)?([\d,]+(?:\.\d{1,2})?)",
            s,
        )
        if budget and budget[1].replace(",", "").replace(".", "").isdigit():
            amount = float(budget[1].replace(",", ""))
            if 0 <= amount <= 10000000:
                patch["budget"] = amount
        allergy = re.fullmatch(
            r"(add|remove) (?:my )?(?:allergen |allergy to )?([\w -]+?)(?: allergy| (?:to|from) (?:my )?(?:allergies|allergens|allergy list))",
            s,
        )
        if allergy:
            try:
                patch[allergy[1]] = Profile.canonical([allergy[2]])[0]
            except ValueError:
                pass
        return "profile", patch
    return None, {}


def cart_command(text, cart, choices):
    """Resolve IDs or unique visible references. Never guess between two lines."""
    s = " ".join(text.lower().split()).strip(" .!?।")
    s = re.sub(r"^(?:please |can you |could you )", "", s)
    hindi_pick = re.fullmatch(
        r"(pehla|pehle|doosra|dusra|teesra)(?: wala)? (?:add|order) (?:karo|kar do)", s
    )
    if hindi_pick:
        ordinal = {"pehla": 1, "pehle": 1, "doosra": 2, "dusra": 2, "teesra": 3}
        s = f"add option {ordinal[hindi_pick[1]]}"
    direct = re.fullmatch(
        r"(?:add|order|get me) (?:(\d{1,3})\s*(?:x\s*)?)?(d\d{4})(?: x?(\d{1,3}))?(?: to (?:my |the )?cart)?",
        s,
    )
    if direct:
        return {
            "operation": "add",
            "dish_id": direct[2].upper(),
            "quantity": int(direct[1] or direct[3] or 1),
        }
    pick = re.fullmatch(
        r"(?:add|choose|pick|order|i'll take) (?:the )?(?:option )?(first|second|third|1|2|3)(?: one| option| dish)?(?: to (?:my )?cart)?",
        s,
    )
    if pick:
        index = {"first": 0, "second": 1, "third": 2, "1": 0, "2": 1, "3": 2}[pick[1]]
        if index >= len(choices):
            return {}
        return {
            "operation": "add",
            "dish_id": choices[index]["id"],
            "quantity": choices[index].get("quantity", 1),
        }
    remove = re.fullmatch(
        r"(?:remove|delete|drop) (?:the )?(.+?)(?: from (?:my |the )?cart)?", s
    )
    count = re.fullmatch(
        r"(?:set|change|make) (?:the )?(?:quantity of )?(.+?)(?: quantity)? (?:to )?(\d{1,3})",
        s,
    )
    if remove or count:
        query = (remove or count)[1]
        matches = [
            d
            for d in cart.items
            if query in {"it", "this", "that", d.id.lower()} or query in d.name.lower()
        ]
        if len(matches) != 1:
            return {}
        return {
            "operation": "remove" if remove else "set",
            "dish_id": matches[0].id,
            "quantity": 1 if remove else int(count[2]),
        }
    return None
