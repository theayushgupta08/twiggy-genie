"""Localize the decision prompts without sending order data to a model."""

import re

PROMPTS = {
    "Where should we deliver your order?": (
        "ऑर्डर कहाँ पहुँचाएँ?",
        "Order kahan deliver karein?",
    ),
    "I couldn't find a smoothie that fits. Here are other options.": (
        "ऐसी स्मूदी नहीं मिली। ये दूसरे विकल्प हैं।",
        "Aisi smoothie nahi mili. Ye doosre options hain.",
    ),
    "I couldn't find a dessert that fits. Here are other options.": (
        "ऐसी मिठाई नहीं मिली। ये दूसरे विकल्प हैं।",
        "Aisa dessert nahi mila. Ye doosre options hain.",
    ),
    "No dish fits that budget.": (
        "इस बजट में कोई डिश नहीं मिली।",
        "Is budget mein koi dish nahi mili.",
    ),
    "Your cart is empty. What would you like?": (
        "आपका कार्ट खाली है। क्या लेंगे?",
        "Cart khaali hai. Kya lenge?",
    ),
    "Cart cleared.": ("कार्ट खाली कर दिया।", "Cart khaali kar diya."),
    "No previous orders found.": (
        "कोई पिछला ऑर्डर नहीं मिला।",
        "Koi pichhla order nahi mila.",
    ),
    "Which cart item should I change?": ("कार्ट में क्या बदलूँ?", "Cart mein kya badloon?"),
    "There is no active preview. Name a dish, or say “review my order” to check out.": (
        "अभी कोई ऑर्डर तैयार नहीं है। डिश बताएँ या चेकआउट के लिए “बस” कहें।",
        "Abhi koi order taiyaar nahi hai. Dish batayein, ya checkout ke liye “bas” boliye.",
    ),
    "No matching dish fits your request. The closest I found:": (
        "वह डिश नहीं मिली। सबसे करीबी विकल्प:",
        "Wo dish nahi mili. Sabse kareeb option:",
    ),
    "You have no active order to cancel. To empty your cart, say “clear cart”.": (
        "रद्द करने के लिए कोई चालू ऑर्डर नहीं है। कार्ट खाली करने के लिए “कार्ट खाली” कहें।",
        "Cancel karne ke liye koi active order nahi hai. Cart khaali karne ke liye “clear cart” boliye.",
    ),
    "Order cancelled": ("ऑर्डर रद्द हो गया", "Order cancel ho gaya"),
    "Nothing will be delivered.": (
        "कुछ डिलीवर नहीं होगा।",
        "Kuch deliver nahi hoga.",
    ),
    "The kitchen has already started, so this order can't be cancelled.": (
        "रसोई में तैयारी शुरू हो चुकी है, इसलिए यह ऑर्डर रद्द नहीं हो सकता।",
        "Kitchen shuru kar chuka hai, isliye ye order cancel nahi ho sakta.",
    ),
    "Should I place this order?": ("क्या यह ऑर्डर कर दूँ?", "Kya ye order kar doon?"),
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
        r"\b(haan|nahi|karo|chahiye|teekha|tikha|mujhe|bina|batao|lao|dikhao|kuch|bhi|doosra|milega|hai|kya|karna|karna hai|chahta|khana|bataiye|mild nahi|mithai|dijiye|dena|kar do|kaise|aur|kam|zyada|sasta)\b",
        text.casefold(),
    ):
        return "mixed"
    if re.fullmatch(
        r"(yes|no|add option [1-3]|add it|review my order|view cart|remove last item|checkout|done)",
        text.strip(" .!?").casefold(),
    ):
        return previous or "en"
    return "en" if re.search("[a-zA-Z]", text) else previous or "en"


def localize(text, language):
    if language == "en":
        return text
    if language == "hi":
        text = re.sub(r"(\d+) min\b", r"\1 मिनट", text)
    text = re.sub(r" at (?=[^\n]+ · ₹)", " — ", text)
    for original, alternatives in PROMPTS.items():
        text = text.replace(original, alternatives[language == "mixed"])
    return re.sub(
        r"Above your ₹(\d+) budget. Approve an exception\?",
        r"₹\1 के बजट से ज़्यादा है। मंज़ूर है?"
        if language == "hi"
        else r"₹\1 ke budget se zyada hai. Manzoor hai?",
        text,
    )
