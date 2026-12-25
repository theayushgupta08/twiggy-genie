"""Work out what someone meant when speech recognition wrote something else.

Two rules keep this safe. A correction never applies to a sentence that rules food
out, because "no X" must block exactly what was said. And it can never turn a reply
into consent: nothing here produces "yes" or "place order".
"""

import json
import re
from difflib import SequenceMatcher
from functools import lru_cache
from pathlib import Path

from . import intent, spoken

PAYMENT = re.compile(
    r"\b(?:credit|debit|gift|visa|atm|pay|payment|paying)\b|क्रेडिट|डेबिट|पेमेंट"
)
# "Card" has no other meaning here once payment cards are ruled out.
CARD = re.compile(r"\b(?:cards?|kart|carts|card's)\b")
# These are ordinary words, so they need the shape of a cart request around them.
SOUNDS = r"(?:cat|car|court|cut|kat|guard|heart|curt|card|art)"
CART_VERB = re.compile(
    rf"\b(clear|empty|show|open|view|check|reset|see|clean)( me)?( my| the| this)? {SOUNDS}$"
)
CART_PLACE = re.compile(rf"\b(in|into|to|from)( my| the| this) {SOUNDS}\b")
RULES_OUT = re.compile(
    r"\b(?:no|not|without|avoid|allerg\w*|free|don'?t|except|never|intoleran\w*|bina|nahi|nahin|mat)\b"
    r"|बिना|नहीं|नही|एलर्जी|मत\b"
)
FILLER = set(
    "a an the some any please add order get give me i we want need would like to have buy bring send "
    "take can could you us my cart basket remove delete find search for show suggest one more another "
    "also and too plate plates portion portions of piece pieces mujhe mujhko chahiye chahie karo kar "
    "do dena lao bhai ek ji aur yes okay ok just only regular large special combo hey genie let's "
    "let lets try now in into from bhi wala wali add-on put place make it that this is are there got".split()
)
# Everyday words that look like a dish word.
COMMON = set(
    "price nice ice slice twice choice juice spice spicy something anything food dish dishes meal "
    "dinner lunch breakfast snack menu cheap cheaper cheapest best good tasty hot cold sweet total "
    "status address budget city option options offer sweets healthy light heavy filling mild usual "
    "restaurant restaurants profile delivery veg vegetarian nonveg non jain vegan hello thanks "
    "indian chinese italian japanese street coastal south north desserts dessert cuisine people "
    "veggie veggies eggless boneless homemade fresh crispy crunchy creamy cheesy juicy yummy delicious "
    "extra double single big small medium half full hungry real classic famous favourite favorite "
    "comforting quick fast late order orders what which how when where who why".split()
)


def cart(text):
    """ "Clear my card" means the cart, unless it is about paying."""
    low = text.casefold()
    if PAYMENT.search(low):
        return text
    if CARD.search(low) or re.search(SOUNDS, low):
        fixed = CARD.sub("cart", low)
        fixed = CART_VERB.sub(r"\1\2\3 cart", fixed.rstrip(" .!?"))
        fixed = CART_PLACE.sub(r"\1\2 cart", fixed)
        if fixed != low.rstrip(" .!?"):
            text = fixed
    return re.sub("(?:कार्ड|काड|कार्टस|कार्ट्स)(?![ऀ-ॿ])", "कार्ट", text)


@lru_cache
def names():
    """Every dish name on the supplied menu, without its size."""
    menu = json.loads(
        (Path(__file__).parent / "v1" / "dishes.json").read_text(encoding="utf-8")
    )
    return sorted({re.sub(r" \(.*", "", row["name"]) for row in menu})


@lru_cache
def vocabulary():
    known = {word for name in names() for word in name.casefold().split()}
    return known | {w for term in intent.WORDS.values() for w in term.split()}


def known(word):
    return word in vocabulary() or word.rstrip("s") in vocabulary()


def close(a, b):
    return SequenceMatcher(None, a, b, autojunk=False).ratio()


def nearest(words):
    """The one dish name, or dish word, that these words sound like."""
    said = "".join(words)
    if len(said) < 5:
        return None
    choices = {}
    for name in names():
        parts = name.casefold().split()
        # "Paneer tikka" is part of "Paneer Tikka Salad".
        for start in range(len(parts)):
            for end in range(start + 2, len(parts) + 1):
                choices[" ".join(parts[start:end])] = "".join(parts[start:end])
        choices[name.casefold()] = "".join(parts)
    if len(words) == 1:
        choices |= {w: w for w in vocabulary() if len(w) > 3}
    ranked = sorted(((close(said, v), k) for k, v in choices.items()), reverse=True)
    return ranked[0][1] if ranked[0][0] >= 0.8 else None


def dish(text):
    """(text with the likely dish, what was said, the dish), or None."""
    low = spoken.together(spoken.latin(text.casefold()))
    if RULES_OUT.search(low):
        return None
    if intent.BRAND.search(low):
        return None
    out, change = [], None
    for part in re.split(r"(\s+and\s+|\s+aur\s+|,\s*|\s+plus\s+)", low):
        body = re.split(r"\b(?:under|below|within|from|at|with|in \d|to my)\b", part)[0]
        said = [
            w
            for w in re.findall(r"[a-z']+", body)
            if w not in FILLER and w not in intent.NUMBERS
        ]
        if (
            1 <= len(said) <= 4
            and not set(said) & COMMON
            and not all(map(known, said))
            and not re.search("[ऀ-ॿ]", " ".join(said))
        ):
            name = nearest(said)
            span = re.search(r"\W+".join(map(re.escape, said)), part)
            if name and span:
                change = change or (span[0], name)
                part = part.replace(span[0], name, 1)
        out.append(part)
    return ("".join(out), *change) if change else None


def unfamiliar(text):
    """A short order for a dish with a word that no dish here has."""
    low = spoken.together(spoken.latin(text.casefold())).strip(" .!?")
    if RULES_OUT.search(low) or intent.BRAND.search(low):
        return False
    order = re.fullmatch(
        r"(?:please )?(?:add|order|get me|give me|i want|i'll have)((?: [a-z]+){2,5})",
        low,
    )
    if not order:
        return False
    said = [w for w in order[1].split() if w not in FILLER and w not in intent.NUMBERS]
    said = [w for w in said if w not in COMMON]
    return len(said) in (2, 3) and any(map(known, said)) and not all(map(known, said))


def hindi(text):
    """A Hindi word one letter away from a dish word, such as "बिरयानि"."""
    if RULES_OUT.search(text):
        return text

    def swap(match):
        word = spoken.plain(match[0])
        if len(word) < 4 or word in spoken.SPELLINGS or word in EVERYDAY:
            return match[0]
        score, best = max((close(word, w), w) for w in spoken.SPELLINGS if len(w) > 3)
        return best if score >= 0.8 else match[0]

    return re.sub("[ऀ-ॣॱ-ॿ]+", swap, text)


EVERYDAY = {
    spoken.plain(w)
    for w in (
        "चाहिए चाहिये दिखाओ दिखाइए बताओ बताइए हटाओ हटाइए जोड़ो जोड़िए मंगाओ मंगवाओ कितना कितनी "
        "कितने टोटल मुझको हमको अपना अपनी मेरा मेरी मेरे खाना खाने खिलाओ रुपये रुपए मिनट अंदर "
        "वाला वाली वाले तीखा मीठा सस्ता सबसे अच्छा अच्छी चालू शुरू करना करके करिए कीजिए दीजिए "
        "रेस्टोरेंट स्टेटस एड्रेस बजट शहर प्रोफाइल मेनू मेन्यू कार्ट खाली साफ पुराने पिछला"
    ).split()
}


def count(text):
    """A reply to "how many?" as a number, or None if it says something else."""
    said = spoken.latin(text.casefold()).strip(" .!?।")
    said = re.sub(r"^(?:umm?|uh|okay|ok|yes|haan|हां|हाँ)[ ,]+", "", said)
    match = re.fullmatch(
        r"(?:(?:just|only|i want|i need|give me|make it|make that|add|total|mujhe|sirf|bas|"
        r"मुझे|सिर्फ|बस|केवल|टोटल)\s+)*(?:a )?([a-z]+(?: dozen)?|\d{1,3})"
        r"(?:\s+(?:please|plates?|pieces?|pcs|portions?|only|times|of them|of those|in total|total|"
        r"chahiye|kar do|kar dena|hi|ही|प्लेट|पीस|चाहिए|चाहिये|कर दो|कर दीजिए|दे दो|जोड़ दो|please))*",
        said,
    )
    if not match:
        return None
    word = match[1]
    return int(word) if word.isdigit() else COUNTS.get(word)


COUNTS = {
    **{word: n for word, n in intent.NUMBERS.items() if word.isascii()},
    # What recognition writes for a single spoken number.
    **{"won": 1, "to": 2, "too": 2, "tu": 2, "tree": 3, "free": 3, "for": 4, "ate": 8},
    **{"char": 4, "chaar": 4, "paanch": 5, "panch": 5, "chhe": 6, "chah": 6},
    **{"saat": 7, "aath": 8, "nau": 9, "das": 10},
    **{"couple": 2, "pair": 2, "dozen": 12, "half dozen": 6},
}
