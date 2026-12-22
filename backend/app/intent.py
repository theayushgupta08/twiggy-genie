"""Extract constraints only. Model output never grants authority to place orders."""

import asyncio
import os
import re
from typing import Literal

import httpx
from pydantic import BaseModel, Field


class Intent(BaseModel):
    action: Literal[
        "add",
        "suggest",
        "ask",
        "swap",
        "quantity",
        "cart",
        "preview",
        "track",
        "usual",
        "remove",
        "clear",
    ] = "ask"
    query: str = Field("", max_length=90)
    cuisine: str = ""
    terms: list[str] = Field(default_factory=list, max_length=20)
    quantity: int = Field(1, ge=1, le=99)
    budget: int | None = Field(None, gt=0)
    eta: int | None = Field(None, gt=0)
    spice: int = Field(0, ge=0, le=5)
    mild: bool = False
    veg: bool = False
    jain: bool = False
    exclude: list[str] = Field(default_factory=list)


WORDS = {
    **{
        w: w
        for w in (
            "prawn",
            "crab",
            "fish",
            "mutton",
            "idli",
            "sambar",
            "vada",
            "paratha",
            "thali",
            "salad",
            "khichdi",
            "noodles",
            "brownie",
            "jamun",
            "rasmalai",
            "custard",
            "chikki",
            "manchurian",
            "bhel",
            "dabeli",
            "chole",
            "rice",
            "fried",
            "dal",
            "puri",
            "bhaji",
            "kadai",
        )
    },
    "paneer": "paneer",
    "पनीर": "paneer",
    "ramen": "ramen",
    "pizza": "pizza",
    "पिज्जा": "pizza",
    "पिज़्ज़ा": "pizza",
    "samosa": "samosa",
    "समोसे": "samosa",
    "समोसा": "samosa",
    "burger": "burger",
    "chicken": "chicken",
    "चिकन": "chicken",
    "egg": "egg",
    "tofu": "tofu",
    "corn": "corn",
    "korma": "korma",
    "biryani": "biryani",
    "dosa": "dosa",
    "kadhai": "kadhai",
    "tikka": "tikka",
}


def parse(message):
    s = message.casefold().replace(",", "")
    i = Intent()

    def has(pattern):
        return re.search(pattern, s)

    venue = has(r"\bfrom\s+([a-z][a-z &'-]{1,62} \d{1,3})\b")
    food = s.replace(venue[0], "") if venue else s
    for term, query in WORDS.items():
        if re.search(r"(?<![a-z])" + term + r"s?(?![a-z])", food):
            if not i.query:
                i.query = query
            i.terms.append(query)
    for c in (
        "Japanese",
        "Italian",
        "Street Food",
        "North Indian",
        "American",
        "South Indian",
        "Chinese",
        "Seafood",
        "Healthy",
        "Desserts",
    ):
        if c.casefold() in s:
            i.cuisine = c
    money = has(
        r"(under|below|less than|up to|upto|budget|within|₹|rs\.?|maximum|max)\s*(?:₹|rs\.?)?\s*(\d+)(?!\d|\s*(?:min|मिनट))"
    ) or has(r"()(\d+)\s*(?:rupees|rs|रुपये|रुपए)")
    if money:
        i.budget = int(money[2]) - int(money[1] in {"under", "below", "less than"})
    eta = has(r"(\d+)\s*(?:min|मिनट)")
    if eta:
        i.eta = int(eta[1])
    i.mild = bool(has("less spicy|mild|not spicy|kam (?:spicy|teekha)|कम तीख"))
    i.spice = 0 if i.mild else 3 if has("spicy|teekha|tikha|तीख|मसालेदार") else 0
    i.veg = bool(has(r"\bveg(?:etarian|gie)?\b|शाकाहारी") and not has(r"non[ -]?veg"))
    i.jain = bool(has("jain|जैन"))
    for label in (
        "shellfish",
        "tree nut",
        "tree_nut",
        "peanut",
        "groundnut",
        "milk",
        "egg",
        "wheat",
        "cashew",
        "soy",
        "sesame",
        "nuts",
        "dairy",
        "gluten",
        "मूंगफली",
        "moongfali",
    ):
        if re.search(r"(?<![a-z])" + label + r"s?(?![a-z])", s) and has(
            "without|no |avoid|allerg|free|बिना|नहीं|bina|nahi|mat "
        ):
            i.exclude.append(label)
            if label in i.terms:
                i.terms.remove(label)
            if label == i.query:
                i.query = ""
    qty = has(
        r"(?:make (?:it|that)|quantity|add|order|set to)\s+(\d+|one|two|three|four)\b(?!\s*(?:min|rupees|rs))"
    ) or has(r"\b(two|three|four|दो|तीन)\s+(?:pizza|samosa|burger|paneer|समोस|पनीर)")
    if not qty:
        qty = has(r"\bfor (two|three|four)\b")
    if qty:
        i.quantity = {"one": 1, "two": 2, "three": 3, "four": 4, "दो": 2, "तीन": 3}.get(
            qty[1], int(qty[1]) if qty[1].isdigit() else 1
        )
    if venue:
        i.query = venue[1]
    if has("track|status|कहाँ"):
        i.action = "track"
    elif has("usual|repeat|last order|पिछला"):
        i.action = "usual"
    elif has("swap|replace|instead|बदल"):
        i.action = "swap"
    elif has("clear cart|empty cart"):
        i.action = "clear"
    elif has("remove|delete|हटाओ"):
        i.action = "remove"
    elif has("make (it|that)|quantity|set to") and qty:
        i.action = "quantity"
    elif has("preview|checkout|check out"):
        i.action = "preview"
    elif has("show cart|view cart|my cart|^cart$|my total|^total$"):
        i.action = "cart"
    elif (
        i.query
        or i.cuisine
        or i.mild
        or i.spice
        or i.jain
        or i.veg
        or i.budget is not None
    ):
        i.action = (
            "suggest"
            if has("suggest|recommend|show|find|options|what|दिखाओ|batao|सुझाओ")
            else "add"
        )
    return i


def provider_reason(response: httpx.Response) -> str:
    """Only return fixed labels. Provider text may contain private inputs."""
    status = response.status_code
    if status == 429:
        return "provider limit"
    if status in (400, 401, 403):
        text = response.text.lower()
        if "leaked" in text:
            return "provider key reported leaked"
        if "api_key_invalid" in text or "api key not valid" in text:
            return "invalid provider key"
        if "api key expired" in text:
            return "expired provider key"
        if "user location" in text:
            return "provider region unsupported"
        if "service_disabled" in text:
            return "provider API disabled"
        if "api_key_" in text or "requests from" in text:
            return "provider key restricted"
        if "billing" in text or "free tier" in text:
            return "provider plan restriction"
        return (
            "provider access denied" if status != 400 else "provider rejected request"
        )
    if status == 404:
        return "model not found"
    return f"provider HTTP {status}"


async def extract(model, key, body):
    # Retry only extraction. Never replay commerce operations or quota failures.
    # Both standard text models are available on the free tier. Preserve
    # any other explicitly selected model, including future deployments.
    alternate = {
        "gemini-3.1-flash-lite": "gemini-3.5-flash-lite",
        "gemini-3.5-flash-lite": "gemini-3.1-flash-lite",
    }.get(model, model)
    async with httpx.AsyncClient(timeout=httpx.Timeout(10, connect=4)) as client:
        for attempt in range(2):
            try:
                response = await client.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent",
                    headers={"x-goog-api-key": key},
                    json=body,
                )
            except (httpx.ConnectError, httpx.ConnectTimeout, httpx.ReadTimeout):
                if attempt:
                    raise
            else:
                if (
                    attempt
                    or response.status_code not in {500, 502, 503, 504}
                    or "retry-after" in response.headers
                ):
                    return model, response.raise_for_status().json()
            model = alternate
            await asyncio.sleep(0.5)


def requests_cart(message: str, local: Intent) -> bool:
    """Resolve an explicit request or a compact, fully constrained meal brief."""
    text = message.strip().casefold()
    if "?" in text or re.search(
        r"\b(?:not|don't|never|maybe|ideas|choices|options|suggestions|recommendations|nahi|nahin|kya)\b",
        text,
    ):
        return False
    if re.match(r"^(?:please\s+)?(?:order|add)\s+", text):
        return True
    if local.query and re.fullmatch(
        r"(?:mujhe|mere liye) .+ (?:chahiye|chahie|lao)[.!]?", text
    ):
        return True
    # A bare brief must specify diet, heat, budget and timing. Leave questions,
    # conversational requests and other text to the model.
    return bool(
        (local.veg or local.jain)
        and (local.spice or local.mild)
        and local.budget
        and local.eta
        and re.match(r"^(spicy|veg|vegetarian|jain|mild|teekha)\b", text)
        and not re.search(
            r"\b(?:can|could|should|would|looking|is|are|or|tell|any|available|list|compare)\b",
            text,
        )
    )


async def interpret(message):
    local = parse(message)
    key = os.getenv("GEMINI_API_KEY", "").strip()
    if not key or local.action in {
        "quantity",
        "remove",
        "clear",
        "cart",
        "track",
        "preview",
        "usual",
        "swap",
    }:
        return local, {"provider": "rules", "tokens": 0}
    model = (
        os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip().removeprefix("models/")
    )
    schema = {
        "type": "OBJECT",
        "properties": {
            "action": {"type": "STRING", "enum": ["ask", "suggest", "add"]},
            "query": {"type": "STRING"},
            "cuisine": {"type": "STRING"},
            "quantity": {"type": "INTEGER"},
            "budget": {"type": "INTEGER"},
            "eta": {"type": "INTEGER"},
            "veg": {"type": "BOOLEAN"},
            "jain": {"type": "BOOLEAN"},
            "mild": {"type": "BOOLEAN"},
            "spice": {"type": "INTEGER"},
            "exclude": {"type": "ARRAY", "items": {"type": "STRING"}},
        },
        "required": ["action"],
    }
    body = {
        "systemInstruction": {
            "parts": [
                {
                    "text": "Leave query and cuisine empty unless a specific dish or cuisine is named. Do not guess a cuisine. Extract a food request in English, Hindi or Hinglish. Use English dish keywords, max budget INR, eta minutes, minimum spice 0 to 5, exclude allergens. Use add for explicit orders and cart additions, suggest for recommendations, ask if ambiguous. Omit missing fields. Never confirm purchases."
                }
            ]
        },
        "contents": [{"role": "user", "parts": [{"text": message}]}],
        "tools": [
            {
                "functionDeclarations": [
                    {
                        "name": "food_request",
                        "description": "Extract user constraints",
                        "parameters": schema,
                    }
                ]
            }
        ],
        "toolConfig": {"functionCallingConfig": {"mode": "ANY"}},
    }
    try:
        model, payload = await extract(model, key, body)
        parts = payload["candidates"][0]["content"]["parts"]
        calls = [part["functionCall"] for part in parts if "functionCall" in part]
        if len(calls) != 1 or calls[0]["name"] != "food_request":
            raise ValueError("Expected exactly one food request")
        data = Intent.model_validate(calls[0]["args"])
        if data.action not in {"ask", "suggest", "add"}:
            raise ValueError("Model action outside the extraction contract")
        if local.quantity != 1:
            data.quantity = local.quantity
        for field in (
            "veg",
            "jain",
            "mild",
            "spice",
            "budget",
            "eta",
            "query",
            "cuisine",
        ):
            if getattr(local, field) or (field == "budget" and local.budget == 0):
                setattr(data, field, getattr(local, field))
        # Generic modifiers belong in structured filters, never in a literal menu search.
        if not local.query and re.fullmatch(
            r"(?:spicy|vegetarian|veggie|veg|food|meal|dish|dishes|something|anything|snack|dinner|lunch|breakfast|mild|\s)+",
            data.query.strip().lower(),
        ):
            data.query = ""
        if (
            not local.cuisine
            and data.cuisine.strip().casefold()
            in {"any", "all", "none", "indian", "vegetarian"}
            and data.cuisine.casefold() not in message.casefold()
        ):
            data.cuisine = ""
        data.terms = local.terms
        data.exclude += local.exclude
        if local.action == "suggest":
            data.action = "suggest"
        elif local.action == "add" and requests_cart(message, local):
            # A reversible cart addition is separate from permission to purchase.
            data.action = "add"
        return data, {
            "provider": model,
            "tokens": payload.get("usageMetadata", {}).get("totalTokenCount", 0),
        }
    except (
        httpx.HTTPError,
        httpx.InvalidURL,
        KeyError,
        IndexError,
        ValueError,
        TypeError,
    ) as exc:
        reason = "invalid model response"
        if isinstance(exc, httpx.HTTPStatusError):
            reason = provider_reason(exc.response)
        elif isinstance(exc, httpx.ConnectError):
            reason = "provider connection failed"
        elif isinstance(exc, httpx.InvalidURL):
            reason = "invalid provider configuration"
        elif isinstance(exc, httpx.TimeoutException):
            reason = "provider timeout"
        elif isinstance(exc, httpx.HTTPError):
            reason = "provider transport error"
        return local, {"provider": "rules-fallback", "tokens": 0, "reason": reason}
