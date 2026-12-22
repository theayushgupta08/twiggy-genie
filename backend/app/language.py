"""Localize the decision prompts without sending order data to a model."""

import re

PROMPTS = {
    "Place this order?": ("यह ऑर्डर करें?", "Order karein?"),
    "Would you like to add anything else?": (
        "और कुछ जोड़ना है?",
        "Aur kuch add karna hai?",
    ),
    "What else would you like to add?": ("और क्या जोड़ें?", "Aur kya add karein?"),
    "Reply yes or no.": ("हाँ या नहीं कहें।", "Haan ya nahi boliye."),
    "This exceeds ₹2,000. Approve this amount separately?": (
        "₹2,000 से ज़्यादा है। अलग से मंज़ूरी दें?",
        "₹2,000 se zyada hai. Alag se manzoor hai?",
    ),
    "Which dish, cuisine or spice level would you like?": (
        "आप क्या खाना चाहेंगे?",
        "Aap kya khana chahenge?",
    ),
    "No matching dish fits your constraints. Would you like a different dish?": (
        "इन शर्तों पर कुछ नहीं मिला। दूसरी डिश देखें?",
        "Koi match nahi mila. Doosri dish dekhein?",
    ),
    "I didn't place an order. Your cart is unchanged.": (
        "ऑर्डर नहीं किया। कार्ट वैसा ही है।",
        "Order nahi kiya. Cart waisa hi hai.",
    ),
    "Order placed": ("ऑर्डर हो गया", "Order ho gaya"),
    "Follow it in Orders.": ("Orders में देखें।", "Orders mein dekhein."),
    "Choose a dish or say “add it” for the first option.": (
        "जोड़ने के लिए ‘जोड़ो’ कहें।",
        "Add karne ke liye ‘add karo’ boliye.",
    ),
    "Order status": ("ऑर्डर की स्थिति", "Order ka status"),
}


def detect(text, previous=None):
    if re.search("[ऀ-ॿ]", text):
        return "hi"
    if re.search(
        r"\b(haan|nahi|karo|chahiye|teekha|tikha|mujhe|bina|batao|lao)\b",
        text.casefold(),
    ):
        return "mixed"
    return previous or "en"


def localize(text, language):
    if language == "en":
        return text
    for original, alternatives in PROMPTS.items():
        text = text.replace(original, alternatives[language == "mixed"])
    return re.sub(
        r"Above your ₹(\d+) budget. Approve an exception\?",
        r"₹\1 के बजट से ज़्यादा है। मंज़ूर है?"
        if language == "hi"
        else r"₹\1 ke budget se zyada hai. Manzoor hai?",
        text,
    )
