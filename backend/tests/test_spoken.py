"""Hindi the way a phone writes it: dish names and English words in Hindi script."""

import pytest

from app import language, spoken
from app.intent import parse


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
