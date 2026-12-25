"""Read what a person must not be served. Unknown allergens are kept, never dropped.

Keeping an unrecognised allergen makes every later safety check fail closed, because
no dish can prove that it is free of an ingredient the menu does not label.
"""

import re

from . import safety

# Words that can follow "allergic to" without naming an ingredient.
FILLER = re.compile(
    r"^(?:the|any|all|some|a|an|my|also|severely|to|eating)\s+"
    r"|\s+(?:products?|items?|stuff|please|too|also|though|either)$"
)
# A new clause starts here, so the ingredient list has ended.
CLAUSE = re.compile(
    r"\b(?:order|get|give|show|find|suggest|recommend|add|want|need|please|so|but|"
    r"for|under|below|within|i|i'm|im|can|could|what|make|with|in|is|are|and\s+(?:i|am|get|order))\b"
)
NOT_INGREDIENTS = {
    "",
    "a",
    "an",
    "any",
    "anything",
    "everything",
    "food",
    "foods",
    "have",
    "it",
    "known",
    "my",
    "no",
    "nothing",
    "of",
    "severe",
    "that",
    "the",
    "this",
    "with",
    # Hindi particles sit between the ingredient and "allergy".
    "ha",
    "hai",
    "ka",
    "ki",
    "koi",
    "se",
}
# The menu labels allergens, not recipes. These can only be matched by dish name.
UNLABELLED = (
    "onion",
    "garlic",
    "mushroom",
    "potato",
    "tomato",
    "coconut",
    "ginger",
    "capsicum",
    "brinjal",
    "coriander",
    "pyaz",
    "lehsun",
    "प्याज",
    "लहसुन",
)
NEGATION = (
    r"(?:\b(?:no|not|without|avoid|avoiding|skip|except|hate|dislike|bina)\b"
    r"|\b(?:don'?t|do not)\s+(?:want|like|eat|need|give me|get me|send|add|order)\b"
    r"|बिना)"
)


def _names(text: str) -> list[str]:
    found = []
    for index, part in enumerate(re.split(r"\s*(?:,|;|&|/|\band\b|\bor\b)\s*", text)):
        ended = CLAUSE.search(part)
        name = (part[: ended.start()] if ended else part).strip(" .!?")
        previous = None
        while previous != name:
            previous, name = name, FILLER.sub("", name).strip()
        # "allergic to milk, spicy dosa" lists one allergen, then a dish.
        guess = index and "," in text and safety.canonical(name) not in safety.ALIASES
        if name not in NOT_INGREDIENTS and len(name.split()) <= 3 and not guess:
            found.append(name)
        if ended or guess:
            break
    return found


def allergens(message: str) -> list[str]:
    """Allergens the person says they have, including ones the menu cannot check."""
    s = message.casefold().replace("’", "'")
    if re.search(
        r"\b(?:not|n't|never)\s+(?:\w+\s+)?allergic\b|\bno (?:\w+ )?allerg", s
    ):
        return []
    found = []
    for match in re.finditer(r"\ballergic to\s+([^.!?;]+)", s):
        found += _names(match[1])
    for match in re.finditer(r"([^\s,.]+)\s+(?:se|से)\s+(?:allerg|एलर्जी)", s):
        found.append(match[1])
    for match in re.finditer(r"\b((?:tree )?[a-z]+)\s+(?:allergy|allergies)\b", s):
        found.append(match[1])
    for match in re.finditer(r"\b([a-z]+)[ -]intoleran", s):
        found.append(match[1])
    return list(
        dict.fromkeys(
            safety.canonical(name) for name in found if name not in NOT_INGREDIENTS
        )
    )


def avoided(message: str, words: dict[str, str]) -> tuple[list[str], list[str]]:
    """Dish words after a negation, and ingredients that the menu does not label."""
    s = message.casefold().replace("’", "'")
    spans = [
        m[1]
        for m in re.finditer(
            NEGATION
            # "not too spicy noodles" rejects the heat, not the noodles.
            + r"\s+(?!(?:(?:too|very|so|that|anything|any) )*(?:spic|teekha|tikha))(.*?)(?=,|[.!?;]|\b(?:but|order|get|give|show|suggest|please|just|under|within|in|i|allerg\w*|wal[aei])\b"
            r"|वाल[ाेी]|$)",
            s,
        )
    ]
    dishes, unlabelled = [], []

    def named(term, text):
        return re.search(r"(?<![a-z])" + term + r"e?s?(?![a-z])", text)

    def follows(term):
        return re.search(
            r"(?<![a-z])"
            + term
            + r"s?(?:\s+(?:nahi|nahin|mat|ke bina)\b|\s*(?:नहीं|मत|के बिना)|[ -]free\b)",
            s,
        )

    for term, name in words.items():
        if any(named(term, span) for span in spans) or follows(term):
            dishes.append(name)
    for term in UNLABELLED:
        if any(named(term, span) for span in spans) or follows(term):
            unlabelled.append(term)
    return list(dict.fromkeys(dishes)), unlabelled


def diet(message: str) -> str:
    """A diet the person claims for themselves, as opposed to one meal's filter."""
    s = message.casefold().replace("’", "'")
    who = r"\b(?:i am|i'm|im|we are|we're|main|mai|hum)\s+(?:a |an |all |both |pure |strictly |strict |mostly )*"
    if re.search(who + r"jain\b|मैं जैन", s):
        return "jain"
    if re.search(who + r"vegan\b", s):
        return "vegan"
    if re.search(who + r"(?:veg|vegetarian|veggie)\b|मैं शाकाहारी", s):
        return "veg"
    return ""


def is_statement(message: str) -> bool:
    """True when a message only describes the person and asks for nothing yet."""
    s = message.casefold()
    return bool(allergens(s) or diet(s)) and not re.search(
        r"\b(?:order|add|get|give|want|need|find|show|suggest|recommend|food|meal|"
        r"lunch|dinner|breakfast|snack|dish|something|anything|spicy|mild|under|"
        r"chahiye|lao|khana|dikhao|batao)\b|चाहिए|दिखाओ|खाना|\?",
        s,
    )
