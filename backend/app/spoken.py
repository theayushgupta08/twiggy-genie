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
    "bowl": "बाउल बोल",
    "bhature": "भटूरे भटूरा",
    "bhel": "भेल",
    "biryani": "बिरयानी बिरियानी",
    "brownie": "ब्राउनी",
    "burger": "बर्गर",
    "butter": "बटर",
    "chaat": "चाट",
    "chettinad": "चेट्टिनाड चेट्टीनाड चेटिनाड",
    "chicken": "चिकन",
    "chikki": "चिक्की",
    "chilli": "चिली चिल्ली",
    "chocolate": "चॉकलेट चोकलेट",
    "chole": "छोले",
    "coffee": "कॉफी कॉफ़ी",
    "crab": "क्रैब केकड़ा",
    "curry": "करी",
    "custard": "कस्टर्ड",
    "dabeli": "दाबेली",
    "dahi": "दही",
    "dhokla": "ढोकला",
    "dum": "दम",
    "egg": "एग",
    "dal": "दाल",
    "dosa": "डोसा डोसे दोसा",
    "fish": "मछली फिश",
    "fried": "फ्राइड फ्राईड",
    "fries": "फ्राइज",
    "fruit": "फ्रूट",
    "fry": "फ्राई",
    "gobi": "गोभी",
    "grilled": "ग्रिल्ड ग्रील्ड",
    "gulab": "गुलाब",
    "hakka": "हक्का",
    "halwa": "हलवा",
    "hyderabadi": "हैदराबादी",
    "ice cream": "आइसक्रीम आइस्क्रीम",
    "idli": "इडली",
    "jalebi": "जलेबी",
    "jamun": "जामुन",
    "jeera": "जीरा",
    "josh": "जोश",
    "kachori": "कचौड़ी कचोरी",
    "kadai": "कढ़ाई कड़ाही कढ़ाही",
    "kathi": "काठी काठि",
    "keema": "कीमा",
    "kheer": "खीर",
    "khichdi": "खिचड़ी",
    "kofta": "कोफ्ता",
    "korma": "कोरमा",
    "kulfi": "कुल्फी",
    "kung": "कुंग",
    "lassi": "लस्सी",
    "lemon": "लेमन",
    "makhani": "मखनी",
    "malai": "मलाई",
    "manchurian": "मंचूरियन",
    "masala": "मसाला",
    "matar": "मटर",
    "medu": "मेदु मेदू",
    "millet": "मिलेट",
    "momo": "मोमो मोमोज मोमोस",
    "mutton": "मटन",
    "mysore": "मैसूर",
    "naan": "नान",
    "noodle": "नूडल नूडल्स",
    "palak": "पालक",
    "paneer": "पनीर",
    "pani": "पानी",
    "pao": "पाओ",
    "paratha": "पराठा पराठे परांठा परांठे",
    "pasta": "पास्ता",
    "pav": "पाव",
    "poha": "पोहा",
    "pulao": "पुलाव",
    "pizza": "पिज्जा पिज़्ज़ा पीजा पीज़ा",
    "prawn": "झींगा झींगे प्रॉन",
    "puri": "पूरी पुरी",
    "quinoa": "क्विनोआ किनोआ",
    "rajma": "राजमा",
    "rasmalai": "रसमलाई",
    "rava": "रवा",
    "rice": "चावल राइस",
    "rogan": "रोगन",
    "roll": "रोल",
    "roti": "रोटी",
    "salad": "सलाद",
    "sambar": "सांभर सांबर साम्बर",
    "samosa": "समोसा समोसे",
    "sandwich": "सैंडविच",
    "schezwan": "शेजवान शेज़वान सेजवान",
    "sev": "सेव",
    "shahi": "शाही",
    "soup": "सूप",
    "sprout": "स्प्राउट्स स्प्राउट",
    "thali": "थाली",
    "tikka": "टिक्का",
    "upma": "उपमा",
    "vada": "वड़ा वडा",
}
ENGLISH = {
    "add": "ऐड एड",
    "checkout": "चेकआउट",
    "combo": "कॉम्बो कॉम्बो कोम्बो कोंबो कॉंबो",
    "large": "लार्ज",
    "me": "मी",
    "my": "माय माई",
    "non": "नॉन",
    "order": "ऑर्डर आर्डर",
    "please": "प्लीज प्लीज़",
    "regular": "रेगुलर",
    "show": "शो",
    "special": "स्पेशल",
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


# Words in restaurant names.
PLACES = {
    "cafe": "कैफे कैफ",
    "coastal": "कोस्टल",
    "corner": "कॉर्नर कार्नर",
    "darbar": "दरबार",
    "desi": "देसी",
    "dragon": "ड्रैगन",
    "express": "एक्सप्रेस",
    "green": "ग्रीन",
    "grill": "ग्रिल",
    "house": "हाउस",
    "hub": "हब",
    "junction": "जंक्शन",
    "kitchen": "किचन",
    "point": "पॉइंट पॉइन्ट प्वाइंट",
    "royal": "रॉयल",
    "spice": "स्पाइस",
    "sweet": "स्वीट",
    "tadka": "तड़का",
    "tiffin": "टिफिन टिफ़िन",
    "urban": "अर्बन",
}
JOINED = (
    ("(?:गोल ?गप्प[ेाो]|पुचका|पानी ?पू?री|पानी ?पुरी)", "पानी पुरी"),
    ("भेल ?(?:पूरी|पुरी)", "भेल पुरी"),
    ("ब(?:ड़|ड)ा ?पाव|व(?:ड़|ड)ापाव", "वडा पाव"),
    ("पावभाजी", "पाव भाजी"),
    ("(?:चा[ऊउओ]|चौ|चो) ?म[ीिेै]?न", "नूडल्स"),
    ("पीनट चिक्की|मूंगफली (?:की )?चिक्की", "peanut चिक्की"),
)


def plain(text: str) -> str:
    """One spelling for letters that are written with or without a dot."""
    return unicodedata.normalize("NFC", text).replace(NUKTA, "")


SPELLINGS = {
    plain(word): latin
    for table in (FOOD, ENGLISH, NUMBERS, PLACES)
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


def together(text: str) -> str:
    """Dish names typed as one word, or by another common name."""
    text = re.sub(r"\b(?:gol ?gapp?[aeo]s?|puchkas?|panipuris?)\b", "pani puri", text)
    text = re.sub(r"\b(pav)(bhaji)\b|\b(bhel)(puri)\b", r"\1\3 \2\4", text)
    text = re.sub(r"\b[vw]ada ?pa[vo]\b", "vada pav", text)
    text = re.sub(
        r"\b(?:hakka )?ch(?:ow|au|ao|o) ?m(?:ei|ie|ee|i|e)ns?\b", "noodles", text
    )
    return re.sub(r"\bchill?[iy](?= (?:paneer|chicken))", "chilli", text)


def latin(text: str) -> str:
    """Spell known dishes, numbers and English words in Latin letters.

    Everything else stays as it was said, so an unknown ingredient is still
    reported by name and still blocks dishes that cannot be checked for it.
    """
    if not re.search("[ऀ-ॿ]", text):
        return text
    # Names written as one word, other names, and a common mishearing of vada pav.
    for said, name in JOINED:
        text = re.sub(said, name, text)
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
