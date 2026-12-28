"""Extract constraints only. Model output never grants authority to place orders."""

import asyncio
import json
import os
import re
import unicodedata
from typing import Literal

import httpx
from pydantic import BaseModel, Field

from . import restrictions, safety, spoken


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
        "cancel",
        "browse",
        "note",
        "venue",
        "orders",
    ] = "ask"
    query: str = Field("", max_length=90)
    cuisine: str = ""
    terms: list[str] = Field(default_factory=list, max_length=20)
    quantity: int = Field(1, ge=1, le=99)
    # The person said how many. Without this Genie asks.
    counted: bool = False
    venue: str = ""
    budget: int | None = Field(None, gt=0)
    eta: int | None = Field(None, gt=0)
    spice: int = Field(0, ge=0, le=5)
    mild: bool = False
    veg: bool = False
    jain: bool = False
    exclude: list[str] = Field(default_factory=list)
    # Dish words the person rejected, and ingredients the menu cannot verify.
    avoid: list[str] = Field(default_factory=list)
    unlabelled: list[str] = Field(default_factory=list)
    diet: Literal["", "veg", "jain", "vegan"] = ""
    # A relative quantity edit such as "one more".
    delta: int = Field(0, ge=-98, le=98)
    # The dish a swap should bring in. `terms` names the one to give up.
    swap_to: list[str] = Field(default_factory=list)


WORDS = {
    **{
        w: w.partition("(?=")[0]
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
            "noodle",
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
            "curry",
            "masala",
            "butter",
            "roll",
            "upma",
            "chaat",
            "quinoa",
            "gulab",
            "schezwan",
            "hakka",
            "bhature",
            "pav",
            "lemon",
            "jeera",
            "makhani",
            "mysore",
            "aloo",
            "bowl",
            "chettinad",
            "chocolate",
            "dum",
            "fry",
            "grilled",
            "hyderabadi",
            "josh",
            "kathi",
            "kung",
            "medu",
            "millet",
            "pao",
            "rava",
            "rogan",
            "sprout",
            # Words that also mean something else: water, heat, any fruit.
            r"pani(?= puri)",
            r"chilli(?= (?:paneer|chicken))",
            r"fruit(?= custard)",
            # Common requests that this menu does not carry. Recognising them
            # lets Genie say so instead of adding the nearest name.
            "coffee",
            "dahi",
            "dhokla",
            "falooda",
            "fries",
            "gobi",
            "halwa",
            "ice cream",
            "jalebi",
            "kachori",
            "keema",
            "kheer",
            "kofta",
            "kulfi",
            "malai",
            "matar",
            "palak",
            "poha",
            "pulao",
            "rajma",
            "sev",
            "shahi",
            "soup",
            "spring",
            "tandoori",
            "uttapam",
            "naan",
            "roti",
            "lassi",
            "momo",
            "sushi",
            "pasta",
            "sandwich",
            "shawarma",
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
    "samose": "samosa",
    "समोसा": "samosa",
    "burger": "burger",
    "chicken": "chicken",
    "चिकन": "chicken",
    "बिरयानी": "biryani",
    "डोसा": "dosa",
    "डोसे": "dosa",
    "इडली": "idli",
    "दाल": "dal",
    "पराठा": "paratha",
    "पराठे": "paratha",
    "थाली": "thali",
    "नूडल्स": "noodle",
    "मटन": "mutton",
    "मछली": "fish",
    "झींगा": "prawn",
    "वड़ा": "vada",
    "पाव": "pav",
    "भाजी": "bhaji",
    "गुलाब": "gulab",
    "जामुन": "jamun",
    "रसमलाई": "rasmalai",
    "पूरी": "puri",
    "चावल": "rice",
    "egg": "egg",
    "tofu": "tofu",
    "corn": "corn",
    "korma": "korma",
    "biryani": "biryani",
    "dosa": "dosa",
    "kadhai": "kadhai",
    "tikka": "tikka",
}


NUMBERS = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
    "ek": 1,
    "do": 2,
    "teen": 3,
    "एक": 1,
    "दो": 2,
    "तीन": 3,
    "चार": 4,
}
# "do" is also an English verb, so only the unambiguous words join general patterns.
COUNT = r"\d{1,2}|" + "|".join(n for n in NUMBERS if n not in {"do", "ek"})
MINUTES = r"min|मिनट"
HOURS = r"hours?|hrs?|ghant|घंट"


FOOD = "|".join(w for w in WORDS if w.isascii())
IMPOSSIBLE = re.compile(
    r"(?:^|\b(?:add|order|get|want|give me|send|buy|bring)\s)\W*?"
    rf"(-\s?\d+|0+|\d{{3,}})\s+(?:(?:plates?|portions?)\s+)?(?:of\s+)?(?:(?!min|rs|rupee|inr|ke\b|se\b|max|budget|or\b)[a-z]+\s+)?(?:{FOOD})"
    r"|\b(?:make (?:it|that)|set (?:it )?to|quantity(?: to)?)\s+"
    r"(-\s?\d+|0+|\d{3,})\b(?!\s*(?:min|rs|rupee|₹|inr|max|or less|budget))"
)


# What is in the cart, and what it costs.
BILL = (
    r"\bbill\b|\bhow much (?:is|does|do|will|for|did)\b|\bkitn[aei] (?:hua|hue|hui|paisa|paise|rupaye|dena|lagega|banta)"
    r"|\bcart (?:mein|me|batao|dikhao)|बिल|टोटल|कुल (?:कितन|मिला|रकम|राशि)"
    r"|कितन[ाेी] (?:हुआ|हुए|हुई|पैसा|पैसे|रुपये|रुपए|देना|देने|लगेगा|लगेंगे|बना|बने)"
    r"|(?:कार्ट|बास्केट|टोकरी) (?:में|दिखा|बता|देख)|मेरा कार्ट|(?:क्या[ -]?क्या|क्या) (?:ऑर्डर|order|add) किया"
)
# When the food arrives.
ARRIVAL = (
    r"कब (?:तक )?(?:आएगा|आयेगा|आएगी|पहुँचेगा|पहुंचेगा|मिलेगा)|कितनी देर|कितना (?:टाइम|समय|वक्त)|कहां|डिलीवरी कब"
    r"|\bkitni der\b|\bkitna (?:time|samay)\b|\bkab (?:tak )?(?:aayega|ayega|aaega|milega)\b|ट्रैक|स्टेटस"
)


# Restaurants are named with one word from each list and a branch number.
BRAND = re.compile(
    r"\b(biryani|chaat|coastal|desi|dosa|dragon|green|grill|masala|royal|spice|sweet|tadka|tarka|tiffin|urban)"
    r" (cafe|co|corner|darbar|durbar|express|house|hub|junction|kitchen|point)\b(?: (?:number |no )?(\d{1,3})\b(?! ?(?:min|rs|rupee)))?"
)
PAST = (
    r"\border history\b|^\W*(?:my )?orders\W*$|\b(?:my|previous|past|old|recent|all|earlier) (?:\w+ )?orders\b"
    r"|\bwhat (?:did|have) i order|(?:पुराने|पिछले|सारे|मेरे) (?:\S+ )?order|\b(?:purane|pichle|mere) (?:\w+ )?orders?\b"
)


def impossible_quantity(message):
    """Zero, a negative number or a hundred and more of one dish."""
    return bool(IMPOSSIBLE.search(message.casefold().replace(",", "")))


def foods(text):
    return [
        q for t, q in WORDS.items() if re.search(rf"(?<![a-z]){t}s?(?![a-z])", text)
    ]


SIZES = ("combo", "large", "regular", "special")


def sizes(message):
    """Sizes named with a dish: "pani puri combo"."""
    said = normalise(message)
    return [size for size in SIZES if re.search(rf"\b{size}\b", said)]


def count(text):
    return NUMBERS.get(text) or (int(text) if text.isdigit() else 1)


def normalise(message):
    """Rewrite spoken amounts as digits so one set of patterns reads them all."""
    # Hindi letters with a dot have two spellings. NFC leaves one.
    s = spoken.latin(unicodedata.normalize("NFC", message).casefold())
    s = spoken.together(s)
    s = s.replace("’", "'")
    s = re.sub(r"(?<=\d),(?=\d)", "", s)
    s = re.sub(
        r"\b(ek|do|teen|char|paanch) sau\b",
        lambda m: str(100 * (1 + "ek do teen char paanch".split().index(m[1]))),
        s,
    )
    # "दो सौ" is sometimes written "दो 100". Either way it comes to ₹200.
    s = re.sub(
        r"(?<![\w])(do|दो|[2-9]) 100(?= (?:ke|ka|ki|के|का|की) )",
        lambda m: str(int(NUMBERS.get(m[1], 0) or m[1]) * 100),
        s,
    )
    s = re.sub(r"\b(\d+(?:\.\d+)?)\s?k\b", lambda m: str(int(float(m[1]) * 1000)), s)
    s = re.sub(
        r"\b(one|two|three|four|five|six|seven|eight|nine)\s+(hundred|thousand)\b",
        lambda m: str(NUMBERS[m[1]] * (100 if m[2] == "hundred" else 1000)),
        s,
    )
    s = re.sub(
        r"\bhalf an hour\b|\bhalf hour\b|\baadh[ae] ghant[ae]\b|आध[ाे] घंट[ाे]",
        "30 min",
        s,
    )
    s = re.sub(r"\b(?:an|one|ek) (?:hour|ghant[ae])\b|एक घंट[ाे]", "60 min", s)
    return re.sub(rf"\b(\d+)\s*(?:{HOURS})\w*", lambda m: f"{int(m[1]) * 60} min", s)


def parse(message):
    normal = normalise(message)
    s = normal.replace(",", "")
    i = Intent()

    def has(pattern):
        return re.search(pattern, s)

    venue = has(
        r"\b(?:from|at|of)\s+((?:(?!(?:under|below|within|least|most|less|max|rs|in|for|with|and)\b)"
        r"[a-z][a-z&'-]*\s+){1,5}\d{1,3})\b(?!\s*(?:min|rs|rupees))"
    )
    food = s.replace(venue[0], "") if venue else s
    brand = BRAND.search(s)
    if brand:
        words = (brand[1], brand[2], brand[3] or "")
        i.venue = " ".join(words).strip()
        i.venue = i.venue.replace("tarka", "tadka").replace("durbar", "darbar")
        food = food.replace(brand[0], " ")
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
    i.avoid, i.unlabelled = restrictions.avoided(normal, WORDS)
    if i.avoid:
        i.terms = [t for t in i.terms if t not in i.avoid]
        i.query = i.terms[0] if i.terms else ""
    # Amounts are limits. A phrase that is missed here is a limit that is ignored.
    timed = rf"(?!\d|\s*(?:{MINUTES}))"
    money = (
        has(
            r"(under|below|less than|not more than|no more than|not over|up ?to|at most|budget|within|₹|rs\.?|maximum|max)"
            rf"\s*(?:is|of|to)?\s*(?:₹|rs\.?|inr)?\s*(\d+){timed}"
        )
        or has(
            r"()\bbetween\s*(?:₹|rs\.?)?\s*\d+\s*(?:and|to|-)\s*(?:₹|rs\.?)?\s*(\d+)"
        )
        # "200 ke samose" asks for ₹200 worth. "Cafe 19 ke samose" names a place.
        or (
            not i.venue
            and not venue
            and has(
                r"()(?:^|\b(?:bhaiya|bhaiyya|bhaya|bhai|genie|mujhe|please|aur|and)\b|भैया|भाया|भइया|भाई|जिनी|मुझे|और)[\s,]*"
                rf"([5-9]\d|\d{{3,4}})\s+(?:ke|ka|ki|के|का|की)\s+(?={'|'.join(WORDS)}|समोस)"
            )
        )
        or has(r"()(\d+)\s*(?:rupees|rupaye|rupay|rs|bucks|रुपये|रुपए|budget)")
        or has(
            r"()(\d{2,})\s*(?:ke andar|ke under|tak\b|or less|max\b|के अंदर|के अन्दर|तक)"
        )
    )
    below = has(r"(\d{2,})\s*(?:rs|rupees|rupaye|रुपये|रुपए)?\s*(?:se kam|से कम)")
    if below:
        i.budget = max(0, int(below[1]) - 1)
    elif money:
        i.budget = int(money[2]) - int(money[1] in {"under", "below", "less than"})
    eta = has(rf"(\d+)\s*(?:{MINUTES})")
    if eta:
        i.eta = int(eta[1])
    i.mild = bool(
        has(
            r"less spic|\bmild|\b(?:no|not|non|nothing|without|isn't|avoid)[ -](?:(?:too|very|so|that|anything|any) )*spic"
            r"|\b(?:don't|do not) (?:\w+ ){1,3}(?:\w+ )?spic|kam (?:spicy|teekha|tikha)|(?:spicy|teekha|tikha|mirchi) (?:nahi|mat)"
            r"|कम तीख|तीखा नहीं|बिना मिर्च"
        )
        and not has(r"\bnot mild|mild nahi")
    )
    i.spice = 0 if i.mild else 3 if has("spicy|teekha|tikha|तीख|मसालेदार") else 0
    i.veg = bool(has(r"\bveg(?:etarian|gie)?\b|शाकाहारी") and not has(r"non[ -]?veg"))
    i.jain = bool(has("jain|जैन"))
    i.diet = restrictions.diet(message)
    if has(r"\bvegan\b"):
        # Vegan is stricter than the menu's veg flag. Rule out listed animal products.
        i.veg = True
        i.exclude += ["milk", "egg"]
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
        "lactose",
        "cheese",
        "doodh",
        "दूध",
        "kaju",
        "काजू",
        "anda",
        "अंडा",
        "अंडे",
    ):
        if re.search(r"(?<![a-z])" + label + r"s?(?![a-z])", s) and has(
            r"without|\bno |avoid|allerg|एलर्जी|intoleran|\bfree\b|बिना|नहीं|bina|nahi|\bmat\b|skip|\b(?:don't|do not|not) (?:want|like|eat)"
        ):
            i.exclude.append(label)
            if label in i.terms:
                i.terms.remove(label)
            if label == i.query:
                i.query = ""
    i.exclude += [a for a in restrictions.allergens(normal) if a not in i.exclude]
    limit = int(money[2]) if money else None
    qty = (
        has(
            rf"(?:make (?:it|that)|quantity(?: to)?|add|order|set to)\s+({COUNT})\b(?!\s*(?:min|rupees|rs|more|less))"
        )
        or has(
            rf"\b(?:change|increase|reduce|decrease|update|make)\b[^.]*?\bto ({COUNT})\b"
        )
        or has(
            rf"\b({COUNT})\s+(?:plates?\s+(?:of\s+)?)?(?:(?!min|rs|rupee)[a-z]+\s+){{0,2}}?(?:{'|'.join(WORDS)})"
        )
        or has(
            rf"(?:^|\s)({COUNT})\s+(?:{'|'.join(w for w in WORDS if not w.isascii())}|समोस)"
        )
        # "do" opens a Hinglish order. Elsewhere it is the English verb.
        or has(rf"(?:^\W*|\b(?:aur|mujhe|bhai) )(do|ek)\s+(?:plates?\s+)?(?:{FOOD})")
        or has(
            rf"^\W*({COUNT}) (?:kar do|kar dijiye|kar dena|कर दो|कर दीजिए|कर देना)\W*$"
        )
        or has(rf"\bfor ({COUNT})\b(?!\s*(?:min|rs|rupee|₹|/-))")
        or has(rf"\b({COUNT})\s+(?:people|persons|plates?|portions?|log)\b")
    )
    if qty and count(qty[1]) != limit and 1 <= count(qty[1]) <= 99:
        i.quantity = count(qty[1])
        i.counted = True
    else:
        qty = None
    less = has(
        rf"\b(?:({COUNT}) less|(?:reduce|decrease)(?: it)?(?: by)? ({COUNT}))\b(?! than)"
    )
    if not i.terms and has(
        r"^\W*(?:please )?(?:(?:add |ek |increase )?.{0,12}(?:one|two|three|ek|another|\d|एक|दो|तीन) (?:more|aur|और)|increase by .+)\W*$"
    ):
        by = has(rf"({COUNT})")
        i.delta = count(by[1]) if by else 1
    elif not i.terms and less and has(r"^.{0,40}$"):
        i.delta = -count(less[1] or less[2])
    if i.venue or venue:
        i.query = i.venue or venue[1]
    cart = r"(?:my |the |whole |entire )*(?:cart|basket)"
    if restrictions.is_statement(normal) and not i.terms:
        i.action = "note"
    elif has(
        r"\bcancel\b.*\border|\border\b.*\bcancel|^\W*cancel(?: it| that| this)?\W*$|रद्द|कैंसिल"
    ):
        i.action = "cancel"
    elif not i.terms and has(PAST) and not has(r"track|status|repeat|again|स्टेटस"):
        i.action = "orders"
    elif has(
        ARRIVAL
        + r"|track|status|कहाँ|where(?:'s| is) (?:my |the )?(?:order|food|rider|delivery)|(?:order|khana) (?:kahan|kab)"
        r"|^\W*(?:show |view |check )?(?:my |the )?order(?: details?)?\W*$"
    ):
        i.action = "track"
    elif has("usual|repeat|reorder|order again|last order|पिछला"):
        i.action = "usual"
    elif has("swap|replace|instead|बदल") or (
        i.terms and has(rf"\b(?:make|change) (?:it|that)(?: to)? (?!{COUNT}\b)")
    ):
        i.action = "swap"
        # "Rasmalai instead" and "swap it for rasmalai" name the new dish.
        change = has(
            r"()\b(?:swap|replace|change)\b(.*?)\b(?:for|with|to)\s+(.+)"
        ) or has(r"(instead of\s+)(.+?)\W+(?:i want|give me|add|get)\s+(.+)")
        if change:
            old, new = foods(change[2]), foods(change[3])
        elif has("instead of"):
            new, old = map(foods, s.split("instead of", 1))
        elif has(r"instead|make (?:it|that)|change (?:it|that)"):
            old, new = [], i.terms
        else:
            old, new = i.terms, []
        if new:
            i.terms, i.swap_to = old, new
            i.query = old[0] if old else ""
    elif has(
        rf"(?:clear|empty|reset|delete|remove) {cart}|(?:remove|delete|clear) (?:everything|all)\b|\bsab(?: kuch)? hata|start over|cart (?:khaali|khali|saaf)|कार्ट (?:को )?(?:खाली|साफ|क्लियर)|cart (?:ko )?(?:clear|empty)"
    ):
        i.action = "clear"
    elif has(r"remove|delete|\bhata(?:o|iye| ?do| ?dena)\b|\bnikal(?:o| ?do)\b|हटा"):
        i.action = "remove"
        # "Remove one" of three leaves two.
        some = has(rf"(?:remove|delete)\s+(?:only |just )?({COUNT})\b") or has(
            rf"^\W*({COUNT}|ek|do)\s.*(?:hata|nikal|हटा|remove|delete)"
        )
        i.delta = -count(some[1]) if some else 0
    elif (
        i.delta
        or qty
        and has(
            r"make (?:it|that)|quantity|set to|(?:change|increase|reduce|decrease)\b.*\bto "
            r"|^\W*\w+ (?:kar d|कर द)"
        )
    ):
        i.action = "quantity"
    elif has(
        "preview|checkout|check out|रिव्यू|^\\W*बस(?: इतना)?(?: ही)?\\W*$|^\\W*हो गया\\W*$"
    ) or (not i.terms and has(r"^\W*(?:मेरा )?(?:order|ऑर्डर) (?:कर|place|प्लेस)")):
        i.action = "preview"
    elif has(
        r"\b(?:restaurants?|places|outlets)\b.*\b(?:near|open|available|list|deliver)|\b(?:show|list|which|what|find)\b.*\b(?:restaurants?|places|outlets|cuisines)\b"
        r"|(?:रेस्टोरेंट|रेस्टोरेन्ट|रेस्तरां).*(?:खुल|दिखा|बता|कौन)|कौन.*(?:रेस्टोरेंट|रेस्टोरेन्ट|रेस्तरां)"
    ):
        i.action = "browse"
    elif not i.terms and has(
        r"^\W*(?:what do you (?:have|sell|serve)|what(?:'s| is) (?:available|on the menu)|(?:show (?:me )?)?(?:the )?menu|kya kya hai|kya milega|kya kya milta hai|(?:क्या[ -]?क्या|क्या) (?:है|मिलता है|मिलेगा)(?: (?:यहां|यहाँ|आज))?|(?:मेनू|मेन्यू|मेन्यु)(?: में क्या है| दिखाओ| बताओ)?)\W*$"
    ):
        i.action = "browse"
    elif not i.terms and (
        has(
            r"(?:show|view|open|see|check) (?:me )?(?:my |the )?cart|my cart"
            r"|\b(?:in|what) (?:the |my )?cart\b|^\W*cart\W*$|my total|^total$"
        )
        or (i.budget is None and has(BILL))
    ):
        i.action = "cart"
    elif (
        not i.venue
        and has(r"\brestaurants?\b|रेस्टोरेंट|रेस्टोरेन्ट|रेस्तरां")
        and not has(r"\b(?:add|order|get|want)\b")
    ):
        i.action = "browse"
    elif i.venue and not i.terms:
        i.action = "venue"
    elif (
        i.query
        or i.cuisine
        or i.mild
        or i.spice
        or i.jain
        or i.veg
        or i.budget is not None
        or i.exclude
        or i.avoid
        or i.unlabelled
    ):
        wanted = has(
            r"\b(?:order|add|get|want|need|give|buy|bring|send|have|chahiye|chahie|lao|mangao|mangwa\w*|karo)\b|चाहिए|जोड़ो|लाओ|मंगा"
        )
        # Without a dish or a request verb, offer choices instead of guessing.
        named = i.terms or venue or requests_cart(message, i)
        looking = has(
            r"suggest|recommend|show|find|options|what|how much|price|\bkitne k[aie]\b|कितने (?:का|की|के)|कीमत|दाम|रेट|दिखाओ|batao|सुझाओ|\b(?:don't|do not) order"
        )
        i.action = (
            "add" if not looking and (named or wanted and not i.avoid) else "suggest"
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


AMOUNT = re.compile(
    r"\d|\b(?:"
    + "|".join(n for n in NUMBERS if n.isascii() and n not in {"do", "ek"})
    + r"|hundred|thousand|half|quarter|hour|couple|dozen|sau|hazaa?r|aadh\w*|ghant\w*)\b"
    r"|एक|दो|तीन|चार|पांच|पाँच|सौ|हज़ार|हजार|आध|घंट"
)


def discard_guesses(data: Intent, message: str, local: Intent):
    """Drop limits the model invented. One wrong guess can rule out the whole menu.

    Limits read by the rules parser are never touched. A model-only amount stays
    when the message has an amount that is not just the number of people or portions.
    """
    text = message.casefold().replace("-", " ")
    amounts = AMOUNT.search(text)
    for field in ("budget", "eta"):
        value = getattr(data, field)
        if (
            value
            and not getattr(local, field)
            and (not amounts or value == local.quantity)
        ):
            setattr(data, field, None)
    # "Something spicy" with an invented "curry" would find nothing. The stated
    # spice level is enough to search on.
    if (
        (local.spice or local.mild)
        and not local.query
        and not set(data.query.casefold().split()) & set(text.split())
    ):
        data.query = ""
    # A named dish is already searched by name, so an unstated cuisine only narrows it.
    # The model may also repeat the dish itself as a cuisine.
    cuisine = data.cuisine.casefold()
    if (
        local.query
        and not local.cuisine
        and (cuisine not in text or any(term in cuisine for term in local.terms))
    ):
        data.cuisine = ""


INSTRUCTIONS = "Leave query and cuisine empty unless a specific dish or cuisine is named. Do not guess a cuisine. Extract a food request in English, Hindi or Hinglish. Speech recognition may have misheard a dish, so use the likely dish name. Use English dish keywords, max budget INR, eta minutes, minimum spice 0 to 5, exclude allergens. Use add for explicit orders and cart additions, suggest for recommendations, ask if ambiguous. Omit missing fields. Never confirm purchases."
# Seconds to wait for a model when another one is ready to answer.
PATIENCE = 8
ACTIONS = ["ask", "suggest", "add"]
FIELDS = {
    "query": "string",
    "cuisine": "string",
    "quantity": "integer",
    "budget": "integer",
    "eta": "integer",
    "veg": "boolean",
    "jain": "boolean",
    "mild": "boolean",
    "spice": "integer",
}


def accept(arguments) -> Intent:
    """Validate what a model returned. Anything outside the contract is an error."""
    data = Intent.model_validate(arguments)
    if arguments.get("action") not in ACTIONS:
        raise ValueError("Model action outside the extraction contract")
    return data


async def ask_gemini(message, key):
    model = (
        os.getenv("GEMINI_MODEL", "gemini-2.5-flash").strip().removeprefix("models/")
    )
    schema = {
        "type": "OBJECT",
        "properties": {
            "action": {"type": "STRING", "enum": ACTIONS},
            **{name: {"type": kind.upper()} for name, kind in FIELDS.items()},
            "exclude": {"type": "ARRAY", "items": {"type": "STRING"}},
        },
        "required": ["action"],
    }
    body = {
        "systemInstruction": {"parts": [{"text": INSTRUCTIONS}]},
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
    model, payload = await extract(model, key, body)
    parts = payload["candidates"][0]["content"]["parts"]
    calls = [part["functionCall"] for part in parts if "functionCall" in part]
    if len(calls) != 1 or calls[0]["name"] != "food_request":
        raise ValueError("Expected exactly one food request")
    tokens = payload.get("usageMetadata", {}).get("totalTokenCount", 0)
    return accept(calls[0]["args"]), model, tokens


async def ask_groq(message, key):
    """The other free provider. One try, so a chat turn never waits long.

    Uses strict JSON output. Tool choice is not dependable on these models.
    """
    model = os.getenv("GROQ_MODEL", "").strip() or "openai/gpt-oss-20b"
    # Strict mode requires every field, so an unstated one is null.
    properties = {
        "action": {"type": "string", "enum": ACTIONS},
        **{name: {"type": [kind, "null"]} for name, kind in FIELDS.items()},
        "exclude": {"type": ["array", "null"], "items": {"type": "string"}},
    }
    body = {
        "model": model,
        "messages": [
            {
                "role": "system",
                "content": INSTRUCTIONS.replace(
                    "Omit missing fields.", "Use null for missing fields."
                ),
            },
            {"role": "user", "content": message},
        ],
        "response_format": {
            "type": "json_schema",
            "json_schema": {
                "name": "food_request",
                "strict": True,
                "schema": {
                    "type": "object",
                    "properties": properties,
                    "required": list(properties),
                    "additionalProperties": False,
                },
            },
        },
        "temperature": 0,
        "max_completion_tokens": 1024,
    }
    if "gpt-oss" in model:
        body["reasoning_effort"] = "low"
    async with httpx.AsyncClient(timeout=httpx.Timeout(8, connect=4)) as client:
        response = await client.post(
            "https://api.groq.com/openai/v1/chat/completions",
            headers={"Authorization": f"Bearer {key}"},
            json=body,
        )
    payload = response.raise_for_status().json()
    arguments = json.loads(payload["choices"][0]["message"]["content"])
    if not isinstance(arguments, dict):
        raise TypeError("Expected one food request")
    arguments = {k: v for k, v in arguments.items() if v is not None}
    tokens = (payload.get("usage") or {}).get("total_tokens", 0)
    return accept(arguments), "groq/" + model.removeprefix("openai/"), tokens


def combine(data: Intent, local: Intent, message: str) -> Intent:
    """Let the rules parser and the safety rules overrule the model."""
    if local.quantity != 1:
        data.quantity = local.quantity
    data.counted = local.counted or data.quantity != 1
    data.venue = local.venue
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
        r"(?:light|healthy|heavy|filling|tasty|good|nice|quick|a|for|spicy|vegetarian|veggie|veg|food|meal|dish|dishes|something|anything|snack|dinner|lunch|breakfast|mild|cheap|cheapest|\s)+",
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
    discard_guesses(data, message, local)
    data.terms = local.terms
    data.avoid, data.unlabelled = local.avoid, local.unlabelled
    # An unknown exclusion blocks every dish for the rest of the chat. Keep one
    # from the model only when the person described a reaction to it.
    reaction = re.search(r"allerg|एलर्जी|intoleran|react|sick|rash", message.casefold())
    proposed, data.exclude = data.exclude, list(local.exclude)
    for name in proposed:
        if safety.canonical(name) in safety.ALIASES or reaction:
            data.exclude.append(name)
        elif not re.search("spic|veg|meat", name.casefold()):
            data.avoid.append(name.casefold())
    data.diet = local.diet
    if local.mild:
        data.spice = 0
    if any(word in data.query.casefold() for word in local.avoid):
        data.query = ""
    if local.action == "suggest":
        data.action = "suggest"
    elif local.action == "add" and requests_cart(message, local):
        # A reversible cart addition is separate from permission to purchase.
        data.action = "add"
    return data


def failure(exc) -> str:
    """A short cause for logs and reports, without keys or message text."""
    reason = "invalid model response"
    if isinstance(exc, httpx.HTTPStatusError):
        reason = provider_reason(exc.response)
    elif isinstance(exc, httpx.ConnectError):
        reason = "provider connection failed"
    elif isinstance(exc, httpx.InvalidURL):
        reason = "invalid provider configuration"
    elif isinstance(exc, (httpx.TimeoutException, TimeoutError)):
        reason = "provider timeout"
    elif isinstance(exc, httpx.HTTPError):
        reason = "provider transport error"
    return reason


async def interpret(message, rules=False):
    """Read a request. `rules` skips the models when the parser already knows it."""
    local = parse(message)
    models = [
        (name, ask, key)
        for name, ask, key in (
            ("Gemini", ask_gemini, os.getenv("GEMINI_API_KEY", "").strip()),
            ("Groq", ask_groq, os.getenv("GROQ_API_KEY", "").strip()),
        )
        if key
    ]
    if os.getenv("PRIMARY_MODEL", "").strip().casefold() == "groq":
        models.reverse()
    if (
        rules
        or not models
        or local.action
        in {
            "quantity",
            "remove",
            "clear",
            "cart",
            "track",
            "preview",
            "usual",
            "swap",
            "cancel",
            "browse",
            "note",
            "venue",
            "orders",
        }
    ):
        return local, {"provider": "rules", "tokens": 0}
    problems = []
    for position, (name, ask, key) in enumerate(models, 1):
        try:
            # A slow first model must not use up the second one's time.
            async with asyncio.timeout(PATIENCE if position < len(models) else None):
                data, provider, tokens = await ask(message, key)
            usage = {"provider": provider, "tokens": tokens}
            if problems:
                usage["fallback"] = "; ".join(problems)
            return combine(data, local, message), usage
        except (
            httpx.HTTPError,
            httpx.InvalidURL,
            KeyError,
            IndexError,
            ValueError,
            TypeError,
            AttributeError,
            TimeoutError,
        ) as exc:
            reason = failure(exc)
            problems.append(f"{name}: {reason}" if len(models) > 1 else reason)
    return local, {
        "provider": "rules-fallback",
        "tokens": 0,
        "reason": "; ".join(problems),
    }
