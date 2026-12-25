"""Hindi the way a phone writes it: dish names and English words in Hindi script."""

import json
import re
from pathlib import Path

import pytest

from app import language, spoken
from app.intent import parse, sizes


@pytest.mark.parametrize(
    ("said", "fields"),
    [
        ("दो मसाला डोसा चाहिए", {"action": "add", "quantity": 2}),
        ("ऐड वन बर्गर", {"action": "add", "query": "burger"}),
        ("टू समोसा प्लीज़", {"action": "add", "quantity": 2, "query": "samosa"}),
        ("तीन कर दो", {"action": "quantity", "quantity": 3}),
        ("वड़ा पाव हटा दो", {"action": "remove", "delta": 0}),
        ("एक हटा दो", {"action": "remove", "delta": -1}),
        ("पाव भाजी मंगा दो", {"action": "add", "quantity": 1}),
        ("तीन सौ के अंदर वेज खाना", {"budget": 300, "veg": True}),
        ("एक सौ बीस रुपये में नाश्ता", {"budget": 120}),
        ("डेढ़ सौ रुपये में नाश्ता", {"budget": 150}),
        ("बीस मिनट में समोसा", {"eta": 20, "query": "samosa"}),
        ("बिना पनीर वाला पिज़्ज़ा", {"avoid": ["paneer"], "terms": ["pizza"]}),
        ("मुझे मशरूम से एलर्जी है", {"action": "note", "exclude": ["मशरूम"]}),
        ("मुझे मूंगफली से एलर्जी है", {"action": "note"}),
    ],
)
def test_hindi_requests(said, fields):
    found = parse(said).model_dump()
    assert {k: found[k] for k in fields} == fields


def test_spelling_with_and_without_the_dot():
    assert spoken.latin("पिज़्ज़ा") == spoken.latin("पिज्जा") == "pizza"
    assert "peanut" in parse("मुझे मूंगफली से एलर्जी है").exclude


def test_other_text_is_untouched():
    for text in ("add two samosas", "मुझे मशरूम नहीं चाहिए"):
        assert spoken.latin(text) == text


def test_removal_is_confirmed_in_hindi():
    assert language.localize("Removed Vada Pav.", "hi") == "Vada Pav हटा दिया।"


def test_every_dish_on_the_menu_is_known_by_its_full_name():
    """A word that is not known is dropped, and the nearest name is ordered instead."""
    menu = json.loads(Path("app/v1/dishes.json").read_text())
    names = {re.sub(r" \(.*", "", dish["name"]) for dish in menu}
    assert len(names) > 40
    for name in names:
        words = set(name.casefold().rstrip("s").split()) - {"veg", "peanut"}
        known = {w for term in parse(f"add 2 {name}").terms for w in term.split()}
        missing = {w for w in words if not any(w.startswith(k) for k in known)}
        assert not missing, f"{name}: {missing}"


@pytest.mark.parametrize(
    "said",
    ["पानी पुरी ऐड कर दो", "पानीपुरी चाहिए", "गोलगप्पे खिलाओ", "add gol gappe", "panipuri"],
)
def test_pani_puri_is_not_any_puri(said):
    assert set(parse(said).terms) == {"pani", "puri"}


def test_words_with_another_meaning_are_not_dishes():
    for said in ("पानी चाहिए", "less chilli please"):
        assert parse(said).terms == []
    # Not on the menu, so it must not become another dish.
    assert "sev" in parse("सेव पूरी जोड़ दो").terms


def test_a_named_size_is_read():
    assert sizes("पानी पुरी कोंबो ऐड कर दो") == sizes("pani puri combo") == ["combo"]


@pytest.mark.parametrize(
    ("said", "action"),
    [
        ("कितना हुआ मेरा टोटल बिल", "cart"),
        ("मेरा बिल बताओ", "cart"),
        ("kitna hua", "cart"),
        ("what is my bill", "cart"),
        ("कितनी देर लगेगी", "track"),
        ("मेरा ऑर्डर कहां है", "track"),
        ("बस इतना ही", "preview"),
        ("मेन्यू में क्या है", "browse"),
        ("कौन से रेस्टोरेंट खुले हैं", "browse"),
        # Asking for a price does not order the dish.
        ("पानी पुरी कितने की है", "suggest"),
        ("how much is paneer tikka", "suggest"),
    ],
)
def test_everyday_questions(said, action):
    assert parse(said).action == action
