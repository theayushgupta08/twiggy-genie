"""Read Hindi script the way phones write it down.

Speech recognition in Hindi also writes English words and dish names in Hindi
script: "ऐड वन बर्गर". The parser knows them in Latin letters, so spell them that way.
"""

import re
import unicodedata

NUKTA = "\u093c"
FOOD = {
    "aloo": "आलू",
    "bhaji": "भाजी",
    "bhature": "भटूरे भटूरा",
    "bhel": "भेल",
    "biryani": "बिरयानी बिरियानी",
    "brownie": "ब्राउनी",
    "burger": "बर्गर",
    "butter": "बटर",
    "chaat": "चाट",
    "chicken": "चिकन",
    "chikki": "चिक्की",
    "chole": "छोले",
    "crab": "क्रैब केकड़ा",
    "curry": "करी",
    "custard": "कस्टर्ड",
    "dabeli": "दाबेली",
    "dal": "दाल",
    "dosa": "डोसा डोसे दोसा",
    "fish": "मछली फिश",
    "fried": "फ्राइड",
    "gulab": "गुलाब",
    "hakka": "हक्का",
    "idli": "इडली",
    "jamun": "जामुन",
    "jeera": "जीरा",
    "kadai": "कढ़ाई कड़ाही कढ़ाही",
    "khichdi": "खिचड़ी",
    "korma": "कोरमा",
    "lassi": "लस्सी",
    "lemon": "लेमन",
    "makhani": "मखनी",
    "manchurian": "मंचूरियन",
    "masala": "मसाला",
    "momo": "मोमो मोमोज मोमोस",
    "mutton": "मटन",
    "mysore": "मैसूर",
    "naan": "नान",
    "noodle": "नूडल नूडल्स",
    "paneer": "पनीर",
    "paratha": "पराठा पराठे परांठा परांठे",
    "pasta": "पास्ता",
    "pav": "पाव",
    "pizza": "पिज्जा पिज़्ज़ा पीजा पीज़ा",
    "prawn": "झींगा झींगे प्रॉन",
    "puri": "पूरी पुरी",
    "rasmalai": "रसमलाई",
    "rice": "चावल राइस",
    "roll": "रोल",
    "roti": "रोटी",
    "salad": "सलाद",
    "sambar": "सांभर सांबर साम्बर",
    "samosa": "समोसा समोसे",
    "sandwich": "सैंडविच",
    "schezwan": "शेजवान शेज़वान सेजवान",
    "thali": "थाली",
    "tikka": "टिक्का",
    "upma": "उपमा",
    "vada": "वड़ा वडा बड़ा",
}
ENGLISH = {
    "add": "ऐड एड",
    "checkout": "चेकआउट",
    "me": "मी",
    "my": "माय माई",
    "non": "नॉन",
    "order": "ऑर्डर आर्डर",
    "please": "प्लीज प्लीज़",
    "show": "शो",
    "spicy": "स्पाइसी",
    "under": "अंडर",
    "veg": "वेज",
    "non veg": "नॉनवेज",
}
NUMBERS = {
    "1": "एक वन",
    "2": "दो टू",
    "3": "तीन थ्री",
    "4": "चार फोर",
    "5": "पांच पाँच फाइव",
    "6": "छह छः छे सिक्स",
    "7": "सात सेवन",
    "8": "आठ एट",
    "9": "नौ नाइन",
    "10": "दस टेन",
    "15": "पंद्रह",
    "20": "बीस",
    "30": "तीस",
    "40": "चालीस",
    "50": "पचास",
}


def plain(text: str) -> str:
    """One spelling for letters that are written with or without a dot."""
    return unicodedata.normalize("NFC", text).replace(NUKTA, "")


SPELLINGS = {
    plain(word): latin
    for table in (FOOD, ENGLISH, NUMBERS)
    for latin, forms in table.items()
    for word in forms.split()
}
# After these, "दो" is "give" and not the number two: "जोड़ दो", "रहने दो".
GIVE = (
    "कर जोड़ हटा मंगा मँगा मंगवा मँगवा भेज दे बता दिखा निकाल बढ़ा घटा लगा ऐड एड डाल बना "
    "रख रहने होने खिला सुना बदल ले आने जाने ला करवा दिला"
)
GIVES = {plain(word) for word in GIVE.split()}
HUNDREDS = {"सौ": 100, "हजार": 1000}


def latin(text: str) -> str:
    """Spell known dishes, numbers and English words in Latin letters.

    Everything else stays as it was said, so an unknown ingredient is still
    reported by name and still blocks dishes that cannot be checked for it.
    """
    if not re.search("[ऀ-ॿ]", text):
        return text
    previous = ""

    def swap(match):
        nonlocal previous
        word = plain(match[0])
        give = word == "दो" and previous in GIVES
        previous = word
        return match[0] if give else SPELLINGS.get(word, match[0])

    text = re.sub("[ऀ-ॣॱ-ॿ]+", swap, text)
    text = re.sub(r"डेढ\u093c? सौ", "150", text)
    text = re.sub("ढाई सौ", "250", text)
    text = re.sub(
        r"(?:(\d{1,2}) )?(सौ|हजार|हज\u093cार)(?![ऀ-ॿ])",
        lambda m: str(int(m[1] or 1) * HUNDREDS[plain(m[2])]),
        text,
    )
    # "एक सौ बीस" is 120. "100 2 समोसे" is not a price and a count joined.
    return re.sub(
        r"(\d+)00 (\d{2})(?= (?:रु|के|तक|से|में))",
        lambda m: str(int(m[1]) * 100 + int(m[2])),
        text,
    )
