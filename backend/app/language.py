"""Localize the decision prompts without sending order data to a model."""

import re

PROMPTS = {
    "You can order 1 to 99 of one dish. How many would you like?": (
        "एक डिश 1 से 99 तक मँगा सकते हैं। कितनी चाहिए?",
        "Ek dish 1 se 99 tak mangwa sakte hain. Kitni chahiye?",
    ),
    "This restaurant can't make that swap within your limits. Your cart is unchanged.": (
        "इस रेस्टोरेंट में वह बदलाव नहीं हो सकता। कार्ट वैसा ही है।",
        "Is restaurant mein wo badlaav nahi ho sakta. Cart waisa hi hai.",
    ),
    "This is a demo, so no payment is taken and there is nothing to refund.": (
        "यह डेमो है। कोई भुगतान नहीं लिया जाता, इसलिए रिफंड भी नहीं है।",
        "Ye demo hai. Koi payment nahi li jaati, isliye refund bhi nahi hai.",
    ),
    "Those are all the dishes that fit. Would you like to change a limit or name a dish?": (
        "इतनी ही डिश मिलीं। सीमा बदलें या कोई डिश बताएँ?",
        "Bas itni hi dishes mili. Limit badlein ya koi dish batayein?",
    ),
    "One order can only come from one restaurant. Switch and remove your current items, or keep them?": (
        "एक ऑर्डर एक ही रेस्टोरेंट से हो सकता है। मौजूदा डिश हटाकर बदलें, या उन्हें रखें?",
        "Ek order ek hi restaurant se ho sakta hai. Purani dish hatakar switch karein, ya unhe rakhein?",
    ),
    "Those dishes are from different restaurants, and one order can only come from one. Which one would you like?": (
        "ये डिश अलग रेस्टोरेंट की हैं, और एक ऑर्डर एक ही से हो सकता है। कौन सी चाहिए?",
        "Ye dishes alag restaurants ki hain, aur ek order ek hi se ho sakta hai. Kaunsi chahiye?",
    ),
    "Kept your order. Also from this restaurant:": (
        "आपका ऑर्डर रखा है। इसी रेस्टोरेंट से:",
        "Aapka order rakha hai. Isi restaurant se:",
    ),
    "From the restaurant in your cart:": (
        "आपके कार्ट वाले रेस्टोरेंट से:",
        "Aapke cart wale restaurant se:",
    ),
    "Your restaurant doesn't have that. The closest there:": (
        "इस रेस्टोरेंट में वह नहीं है। सबसे मिलता-जुलता:",
        "Is restaurant mein wo nahi hai. Sabse milta-julta:",
    ),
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
    "No matching restaurant has all of those dishes within your limits. Which one should I start with?": (
        "एक ही रेस्टोरेंट में ये सब डिश नहीं मिलीं। पहले कौन सी लें?",
        "Ek hi restaurant mein ye sab dishes nahi mili. Pehle kaunsi lein?",
    ),
    "I can do everything here: find restaurants and dishes, change your cart, place, track or cancel an order, and update your address. I always ask before ordering. Try “spicy veg under ₹300”, “clear my cart” or “where is my order”. What would you like?": (
        "मैं रेस्टोरेंट और खाना ढूँढ सकता हूँ, कार्ट बदल सकता हूँ, ऑर्डर कर, ट्रैक या रद्द कर सकता हूँ, और पता बदल सकता हूँ। ऑर्डर से पहले हमेशा पूछता हूँ। “300 रुपये के अंदर कुछ तीखा”, “मेरा बिल बताओ” या “मेरा ऑर्डर कहाँ है” कहकर देखें। क्या लेंगे?",
        "Main restaurant aur khana dhoondh sakta hoon, cart badal sakta hoon, order kar, track ya cancel kar sakta hoon, aur address badal sakta hoon. Order se pehle hamesha poochta hoon. “300 ke andar kuch teekha”, “bill batao” ya “order kahan hai” bolkar dekhein. Kya lenge?",
    ),
    "restaurants are open for your profile. Top picks:": (
        "रेस्टोरेंट खुले हैं। सबसे अच्छे:",
        "restaurants khule hain. Sabse achhe:",
    ),
    "Which one would you like to order from?": (
        "किससे मँगाना है?",
        "Kis se mangwana hai?",
    ),
    "Which dish should I add?": ("कौन सी डिश जोड़ूँ?", "Kaunsi dish add karoon?"),
    "I don't know that exact dish. The closest I found:": (
        "वह डिश ठीक से नहीं पहचानी। सबसे करीबी:",
        "Wo dish theek se nahi pehchani. Sabse kareeb:",
    ),
    "On the menu:": ("मेनू में:", "Menu mein:"),
    "Your recent orders:": ("आपके पिछले ऑर्डर:", "Aapke pichle orders:"),
    "Say “show restaurants” to see what is open.": (
        "खुले रेस्टोरेंट देखने के लिए “रेस्टोरेंट दिखाओ” कहें।",
        "Khule restaurants ke liye “restaurants dikhao” boliye.",
    ),
    "You have no saved address.": ("कोई पता सेव नहीं है।", "Koi address save nahi hai."),
    "What is the full delivery address?": (
        "पूरा डिलीवरी पता क्या है?",
        "Poora delivery address kya hai?",
    ),
    "Delivery address saved:": (
        "डिलीवरी पता सेव हो गया:",
        "Delivery address save ho gaya:",
    ),
    "placed. Waiting for the restaurant to accept it.": (
        "ऑर्डर मिल गया। रेस्टोरेंट के स्वीकार करने का इंतज़ार है।",
        "order mil gaya. Restaurant ke accept karne ka intezaar hai.",
    ),
    "accepted. The restaurant will start cooking soon.": (
        "रेस्टोरेंट ने स्वीकार कर लिया। खाना जल्दी बनना शुरू होगा।",
        "restaurant ne accept kar liya. Khana jaldi banna shuru hoga.",
    ),
    "preparing. Your food is being cooked.": (
        "खाना बन रहा है।",
        "khana ban raha hai.",
    ),
    "out for delivery. Your food is on the way.": (
        "खाना रास्ते में है।",
        "khana raaste mein hai.",
    ),
    "delivered. Enjoy your meal!": (
        "खाना पहुँच गया। मज़े से खाइए!",
        "khana pahunch gaya. Mazze se khaiye!",
    ),
    "cancelled. Nothing will be delivered.": (
        "रद्द हो गया। कुछ डिलीवर नहीं होगा।",
        "cancel ho gaya. Kuch deliver nahi hoga.",
    ),
    "I stopped there. The rest of your message is not done.": (
        "मैं यहीं रुक गया। आपके मैसेज का बाकी काम नहीं हुआ।",
        "Yahin ruk gaya. Aapke message ka baaki kaam nahi hua.",
    ),
    "I can do 10 things at a time. Please send the rest again.": (
        "एक बार में 10 काम हो सकते हैं। बाकी दोबारा भेजिए।",
        "Ek baar mein 10 kaam ho sakte hain. Baaki dobara bhejiye.",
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
    "I can't check any dish until you change that. Open Profile to edit your allergies.": (
        "इसे बदलने तक मैं कोई डिश जाँच नहीं सकता। Profile में एलर्जी बदलें।",
        "Ise badalne tak main koi dish check nahi kar sakta. Profile mein allergy badlein.",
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
    # Last, because longer sentences above end the same way.
    "What would you like?": ("क्या लेंगे?", "Kya lenge?"),
}


ASKED = (
    (
        r"How many ([^\n]+?) would you like in total\?",
        r"\1 कुल कितने चाहिए?",
        r"\1 total kitne chahiye?",
    ),
    (
        r"How many ([^\n]+?) would you like\?",
        r"\1 कितने चाहिए?",
        r"\1 kitne chahiye?",
    ),
    (
        r"I heard “([^”\n]+)” and took it as ([^\n]+?)\.(?=\n)",
        r"मैंने “\1” सुना और \2 समझा।",
        r"Maine “\1” suna aur \2 samjha.",
    ),
    (r"(?m)^(.+) isn't in your cart\.", r"\1 कार्ट में नहीं है।", r"\1 cart mein nahi hai."),
    (r"(.+) is open\. ", r"\1 खुला है। ", r"\1 khula hai. "),
    (
        r"There is more than one ([^\n]+):",
        r"\1 नाम के एक से ज़्यादा रेस्टोरेंट हैं:",
        r"\1 naam ke ek se zyada restaurants hain:",
    ),
    (
        r"I couldn't find an open ([^\n]+?) for you in your city\.",
        r"आपके शहर में खुला \1 नहीं मिला।",
        r"Aapke city mein khula \1 nahi mila.",
    ),
    (
        r"Your delivery address is ([^\n]+)\.",
        r"आपका डिलीवरी पता: \1",
        r"Aapka delivery address: \1",
    ),
    (r"Your delivery city is (\w+)\.", r"आपका शहर \1 है।", r"Aapka city \1 hai."),
    (
        r"Delivery city changed to (\w+)\.",
        r"शहर बदलकर \1 कर दिया।",
        r"City badalkar \1 kar diya.",
    ),
    (
        r"Your budget is (?:now )?₹(\d+) an order\.",
        r"आपका बजट ₹\1 प्रति ऑर्डर है।",
        r"Aapka budget ₹\1 per order hai.",
    ),
)


STAGES = {
    "placed": ("मिल गया", "mil gaya"),
    "accepted": ("स्वीकार हुआ", "accept hua"),
    "preparing": ("बन रहा है", "ban raha hai"),
    "out for delivery": ("रास्ते में", "raaste mein"),
    "delivered": ("पहुँच गया", "pahunch gaya"),
    "cancelled": ("रद्द", "cancel"),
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
    text = re.sub(
        r"Your total is ₹(\d+)\.",
        r"कुल बिल ₹\1 है।" if language == "hi" else r"Total bill ₹\1 hai.",
        text,
    )
    text = re.sub(
        rf"(?m)(₹\\d+ · )({'|'.join(STAGES)})$",
        lambda m: m[1] + STAGES[m[2]][language == "mixed"],
        text,
    )
    for pattern, hindi, mixed in ASKED:
        text = re.sub(pattern, hindi if language == "hi" else mixed, text)
    text = re.sub(
        r"(?m)^Removed ([^\n]+)\.$",
        r"\1 हटा दिया।" if language == "hi" else r"\1 hata diya.",
        text,
    )
    text = re.sub(r" at (?=[^\n]+ · ₹)", " — ", text)
    text = re.sub(
        r"Your cart is from ([^\n]+?)\. ([^\n]+) is from ([^\n]+)\.",
        r"आपका कार्ट \1 का है। \2 \3 से है।"
        if language == "hi"
        else r"Aapka cart \1 ka hai. \2 \3 se hai.",
        text,
    )
    for original, alternatives in PROMPTS.items():
        text = text.replace(original, alternatives[language == "mixed"])
    return re.sub(
        r"Above your ₹(\d+) budget. Approve an exception\?",
        r"₹\1 के बजट से ज़्यादा है। मंज़ूर है?"
        if language == "hi"
        else r"₹\1 ke budget se zyada hai. Manzoor hai?",
        text,
    )
