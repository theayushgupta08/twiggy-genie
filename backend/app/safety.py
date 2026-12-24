"""Deterministic cart policy. No free-form catalogue text authorizes an action."""

import re
import unicodedata

# Canonical labels for the two catalogue formats.
ALIASES = {
    "peanut": (
        "peanuts",
        "groundnut",
        "groundnuts",
        "peanut butter",
        "arachis",
        "moongfali",
        "mungfali",
        "मूंगफली",
        "मूँगफली",
    ),
    "cashew": ("cashews", "cashew nut", "cashew nuts", "kaju", "काजू"),
    "milk": (
        "dairy",
        "milk products",
        "lactose",
        "paneer",
        "casein",
        "whey",
        "ghee",
        "cheese",
        "doodh",
        "दूध",
        "पनीर",
    ),
    "soy": ("soya", "soya bean", "soya beans", "soy bean", "soy beans", "tofu", "सोया"),
    "egg": ("eggs", "egg white", "egg yolk", "anda", "अंडा", "अंडे"),
    "wheat": ("gluten", "atta", "maida", "गेहूं", "गेहूँ"),
    "sesame": ("sesame seeds", "sesame seed", "til", "tahini", "तिल"),
    "shellfish": ("prawn", "prawns", "shrimp", "crab", "lobster"),
    "nuts": ("nut", "mixed nuts"),
    "tree nuts": ("tree nut",),
}
# The official menus never label sesame, so no dish can be cleared of it.
CHECKED = ALIASES.keys() - {"sesame"}
GROUPS = {"nuts": {"cashew", "peanut"}, "tree nuts": {"cashew"}}


UNLABELLED = "Menus do not label a saved allergy:"


def key(value):
    return "".join(
        c
        for c in unicodedata.normalize("NFKC", value).casefold()
        if not c.isspace() and c not in "-_‐‑–" and unicodedata.category(c) != "Cf"
    )


LOOKUP = {
    key(alias): name for name, aliases in ALIASES.items() for alias in (name, *aliases)
}


def canonical(value: str) -> str:
    return LOOKUP.get(key(value), value.strip().casefold())


# Ways people write "I have no allergies" in a box that asks for allergies.
NONE = {
    key(word)
    for word in (
        "none", "no", "nil", "na", "n/a", "nope", "nothing", "not any", "null",
        "no allergy", "no allergies", "none known", "nahi", "koi nahi", "kuch nahi",
        "नहीं", "कोई नहीं", "कुछ नहीं",
    )
}  # fmt: skip


def listed(values):
    """Read allergies as people type them: "None", or several in one entry."""
    names = []
    for value in values:
        for part in [value] if key(value) in NONE else SEPARATORS.split(value):
            name = re.sub(r"(?i)\s+allerg(?:y|ies|ic)$", "", part.strip(" .!-"))
            if name and key(name) not in NONE:
                names.append(canonical(name))
    return sorted(set(names))


SEPARATORS = re.compile(r"[,;/&\n]|\b(?:and|or|aur)\b", re.IGNORECASE)


def unlabelled(values):
    """Allergies that no menu label covers, so no dish can be cleared."""
    return sorted(expand(listed(values)) - CHECKED)


def expand(values):
    labels = set()
    for value in values:
        name = canonical(value)
        labels.update(GROUPS.get(name, {name}))
    return labels


def allergens_known(dish):
    # v1 validates the required array on import. [] explicitly lists no
    # allergens. Legacy records without any links have unknown coverage.
    labels = dish["allergens"] if isinstance(dish, dict) else dish.allergens
    return bool(labels) or (
        labels == []
        and (
            dish.get("id", "") if isinstance(dish, dict) else getattr(dish, "id", "")
        ).startswith("D")
    )


def diet_allows(dish, diet):
    if dish.diet not in {"Veg", "Egg", "Non-veg"}:
        return False
    if dish.jain and dish.diet != "Veg":
        return False
    if dish.diet == "Veg" and "egg" in expand(dish.allergens):
        return False
    return {
        "veg": dish.diet == "Veg",
        "jain": dish.diet == "Veg" and dish.jain,
        "eggetarian": dish.diet in {"Veg", "Egg"},
        "nonveg": True,
    }.get(diet, False)


def problems(dishes, profile):
    errors = set()
    if len({d.restaurant_id for d in dishes}) > 1:
        errors.add("Clear your cart before switching restaurants.")
    restrictions = expand(listed(profile.allergens))
    if unknown := unlabelled(profile.allergens):
        errors.add(f"{UNLABELLED} {', '.join(unknown)}. Change it in the profile.")
    for dish in dishes:
        if not dish.is_open:
            errors.add("This restaurant is closed.")
        if dish.city != profile.city:
            errors.add(
                "Choose a restaurant in your delivery city or update your profile."
            )
        if not diet_allows(dish, profile.diet):
            errors.add("A dish conflicts with your diet.")
        labels = expand(dish.allergens)
        if restrictions and (not allergens_known(dish) or labels - ALIASES.keys()):
            errors.add("Allergen information is incomplete for your profile.")
        if labels & restrictions:
            errors.add("A dish contains a saved allergen.")
    return sorted(errors)


def approvals(total: int, budget: int) -> list[str]:
    steps = []
    if total > budget:
        steps.append("above_budget")
    if total > 2000:
        steps.append("high_value")
    return steps
