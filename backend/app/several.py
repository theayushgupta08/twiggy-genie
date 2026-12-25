"""Do everything one message asks for: "clear my cart, show pizza and track my order".

A message is only cut where a new request starts, so "dosa and idli", "spicy and under
₹300" and an address stay whole. Two rules keep this safe. A message with several
requests can ask for a review but never approves or places an order. And an allergy
or diet anywhere in it is noted before any dish is chosen.
"""

import re
from dataclasses import dataclass, field

from . import dialogue, errands, heard, intent, restrictions

MOST = 10
SHOWN = 9
JOIN = re.compile(
    r"\s*(?:,(?!\d)|;|\n|(?<!\brs)(?<!\bno)[.!?](?=\s)|।|&|\+)\s*"
    r"|\s+(?:and|then|also|plus|after that|aur|phir|fir|uske baad|और|फिर|फ़िर|उसके बाद|साथ ही)(?=\s)",
    re.I,
)
VERB = re.compile(
    r"\b(?:show|suggest|recommend|find|search|add|order|get|give|bring|want|need|buy|"
    r"dikha\w*|batao|chahiye|chahie|jodo|lao|mangao|mangwa\w*|add kar\w*|sujhao)\b"
    r"|दिखा|सुझा|चाहि|जोड़|जोड\u093c|ऐड|एड कर|लाओ|मंगा|मँगा|मंगवा|ऑर्डर कर"
)
LOOKING = re.compile(
    r"\b(?:show|suggest|recommend|find|search|dikha\w*|batao|sujhao)\b|दिखा|सुझा"
)
VAGUE = re.compile(r"\b(?:it|that|this|them|these|isko|ise|usko)\b|इसे|इसको|उसे|उसको")
NOT = re.compile(
    r"^(?:but |par |lekin )?(?:no|not|don'?t|do not|without|avoid|bina|except|never|बिना|मत)\b"
)
INSTEAD = re.compile(r"\binstead\b|बदले|की जगह")
FOOD = {"add", "suggest"}
KINDS = {
    "clear",
    "cart",
    "track",
    "cancel",
    "preview",
    "orders",
    "browse",
    "venue",
    "usual",
    "remove",
    "swap",
    "quantity",
}
# What a reply can leave waiting for an answer, the most important first.
WAITING = ("pending", "awaiting", "switch", "counting", "shopping")
LATER = re.compile(
    r"\n?(?:Would you like to add anything else\?|How many [^\n]+ would you like(?: in total)?\?)$"
)
WHAT = re.compile(r" ?What would you like\?$")
CHOOSE = " Choose a dish or say “add it” for the first option."
STOPPED = "I stopped there. The rest of your message is not done."
TOO_MANY = f"I can do {MOST} things at a time. Please send the rest again."


@dataclass
class Part:
    text: str
    kind: str
    start: int = 0
    pieces: list = field(default_factory=list)


def bare(text):
    return text.strip().casefold().strip(" .!?।,")


def limits(plan):
    return bool(
        plan.budget is not None or plan.eta or plan.spice or plan.mild or plan.veg
    )


def kind(piece, state, first):
    """The request that starts here, or "" when this belongs to its neighbour."""
    phrase = bare(heard.cart(piece))
    if not phrase:
        return ""
    if first:
        if (
            state.get("pending")
            and dialogue.DECLINE.match(phrase)
            and len(phrase.split()) < 4
        ):
            return "answer"
        if state.get("counting") and heard.count(phrase) is not None:
            return "answer"
        switch = state.get("switch")
        if switch and dialogue.switch_reply(phrase, switch) in {"switch", "keep"}:
            return "answer"
        if dialogue.chosen(phrase, state.get("options", [])):
            return "add"
    if NOT.match(phrase) or re.fullmatch("cancel(?: it| that| this)?", phrase):
        return ""
    plan = intent.parse(phrase)
    if restrictions.is_statement(intent.normalise(phrase)) and not plan.terms:
        # Only "I am allergic to…" and similar. A lone "peanuts" extends a list.
        return "note" if len(phrase.split()) > 2 else ""
    if dialogue.ADD_IT.match(phrase):
        return "add"
    if phrase in dialogue.REVIEW or phrase in dialogue.PLACE:
        return "preview"
    if (
        re.search(errands.ADDRESS + r"|\bcity\b|शहर|सिटी|budget|बजट", phrase)
        and (re.search(errands.CHANGES, phrase) or re.match(errands.ASKS, phrase))
        and not plan.terms
    ):
        return "details"
    if plan.action in KINDS:
        return plan.action
    if dialogue.service(phrase):
        return "info"
    if dialogue.MORE.search(phrase):
        return "suggest"
    if not VERB.search(phrase):
        return ""
    known = plan.terms or plan.cuisine or plan.venue
    if VAGUE.search(phrase) and not known:
        return ""
    if not known:
        said = set(re.findall(r"[^\W\d_]+", phrase)) - heard.FILLER
        said = {w for w in said if not VERB.search(w)}
        if not said:
            return ""
        if limits(plan) and not LOOKING.search(phrase):
            # "…and I want something under ₹300" narrows the dish before it.
            return ""
    return "suggest" if LOOKING.search(phrase) else "add"


def split(text, state):
    """The separate requests in a message, in order. One item means leave it alone."""
    cuts = [m.span() for m in JOIN.finditer(text)]
    starts, ends = [0, *(b for _, b in cuts)], [*(a for a, _ in cuts), len(text)]
    parts, begin = [], None
    for start, end in zip(starts, ends):
        piece = text[start:end]
        if not piece.strip():
            continue
        if begin is None:
            begin = start
        found = kind(piece, state, not parts)
        last = parts[-1] if parts else None
        together = last and (
            not found
            or (found == last.kind == "add")
            # "No, cancel the order" refuses the preview. It is not an older order.
            or (found == "cancel" and last.kind == "answer")
            or (INSTEAD.search(bare(piece)) and last.kind in FOOD | {"remove"})
        )
        if together:
            target = last
            if last.kind not in FOOD and limits(intent.parse(piece)):
                # "Show pizza, clear my cart, under ₹300" limits the pizza.
                target = next((p for p in reversed(parts) if p.kind in FOOD), last)
            if target is last:
                last.text = text[last.start : end]
            else:
                target.text += " " + piece
            target.pieces.append(piece)
        elif found:
            begin = start if parts else begin
            parts.append(Part(text[begin:end], found, begin, [piece]))
        # A piece before the first request, such as "hi", stays in front of it.
    parts = [each for part in parts for each in dishes(part)]
    if state.get("awaiting") and parts and parts[0].kind in FOOD | {"answer", "info"}:
        return [Part(text, "")]  # This may be an address.
    notes = [p for p in parts if p.kind == "note"]
    rest = [p for p in parts if p.kind != "note"]
    if len(rest) < 2 and not (rest and notes and rest[0].kind not in FOOD):
        return [Part(text, "")]
    # An allergy applies to every dish. A review shows the cart after every change.
    review = [p for p in rest if p.kind == "preview"][-1:]
    rest = [p for p in rest if p.kind != "preview"]
    if len(notes + rest + review) < 2:
        # Never turn "review and place my order" into a bare "place my order".
        return [Part(text, "")]
    for part in notes + rest + review:
        part.text = part.text.strip(" ,")
    return notes + rest + review


def dishes(part):
    """ "Show me pizza and biryani" asks to see two dishes, not one with both names."""
    if part.kind != "suggest" or len(part.pieces) < 2:
        return [part]
    groups = [g for g in (intent.foods(piece) for piece in part.pieces) if g]
    names = [set(name.casefold().split()) for name in heard.names()]
    everything = {t for g in groups for t in g}
    if (
        len(groups) < 2
        or any(set(a) <= set(b) for a in groups for b in groups if a is not b)
        or any(everything <= name for name in names)
        or intent.parse(part.text).exclude
        or intent.parse(part.text).avoid
    ):
        return [part]
    whole = intent.normalise(part.text)
    found = []
    for group in groups:
        # Keep the limits for each dish: "pizza and biryani under ₹300".
        said = whole
        for term in everything - set(group):
            said = re.sub(rf"(?<![a-z]){re.escape(term)}s?(?![a-z])", " ", said)
        found.append(Part(said, "suggest", pieces=[said]))
    return found


def once(replies):
    """Show a line that several replies share, such as the cart, only the last time."""
    kept, later = [], set()
    for reply in reversed(replies):
        lines = reply.splitlines()
        fresh = [line for line in lines if line not in later]
        later |= set(lines)
        if fresh:
            kept.append("\n".join(fresh))
    return kept[::-1]


async def answer(text, state, decide, failure):
    """Run each request through `decide` and join the replies into one."""
    parts = split(text, state)
    if len(parts) == 1:
        return await decide(text, False)
    late, parts = parts[MOST:], parts[:MOST]
    replies, waiting, options, cards = [], [], [], []
    shown, stopped = 0, False
    named = sum(p.kind == "suggest" for p in parts) > 1
    for index, part in enumerate(parts):
        state.pop("cards", None)
        before = state.get("options")
        try:
            # The rules already read this part, so a model call is only for a new dish.
            plan = intent.parse(part.text)
            reply = await decide(part.text, bool(plan.terms or plan.cuisine))
        except failure as problem:
            reply, stopped = str(problem), True
        if meant := state.pop("meant", None):
            reply = f"I heard “{meant[0]}” and took it as {meant[1]}.\n{reply}"
        fresh = state.get("cards", [])
        if state.get("options") and state["options"] is not before:
            shown = index
            options.append((state["options"], fresh))
        elif fresh:
            cards = fresh
        if part.kind == "clear":
            # Questions about dishes that are no longer in the cart.
            waiting = [w for w in waiting if w[1] in {"pending", "awaiting"}]
        waiting += [(index, key, state.pop(key)) for key in WAITING if key in state]
        if named and plan.terms and re.match(r"No |Your restaurant|I couldn", reply):
            # Say which of the dishes is missing.
            said = intent.normalise(part.text)
            words = sorted(plan.terms, key=lambda t: said.find(t))
            reply = f"{' '.join(words).title()}: {reply}"
        replies.append(reply)
        if stopped:
            if index + 1 < len(parts):
                replies.append(STOPPED)
            break
    if options:
        # Number every dish on screen once, so "option 4" means what it says.
        each = max(1, SHOWN // len(options))
        # Alternate between the searches, so the first of each is seen first.
        merged, seen = [], set()
        lists = [list(zip(*pair))[:each] for pair in options]
        for row in range(each):
            for found in lists:
                if row < len(found) and found[row][1]["id"] not in seen:
                    seen.add(found[row][1]["id"])
                    merged.append(found[row])
        state["options"] = [choice for choice, _ in merged]
        state["suggested"] = state["options"][0]
        cards = [{**card, "option": n} for n, (_, card) in enumerate(merged, 1)]
        # "2" would be unclear between a quantity and the dishes shown after it.
        waiting = [
            w for w in waiting if w[1] not in {"counting", "shopping"} or w[0] > shown
        ]
    if cards:
        state["cards"] = cards
    # Ask one question, at the end.
    owner = (
        min(waiting, key=lambda w: (WAITING.index(w[1]), -w[0]))[0] if waiting else -1
    )
    for index, key, value in waiting:
        if index == owner:
            state[key] = value
    question = ""
    for index in range(len(replies)):
        if asked := LATER.search(replies[index]):
            replies[index] = LATER.sub("", replies[index])
            if index == owner:
                question = asked[0].strip()
        elif index != owner:
            if options or index < len(replies) - 1:
                replies[index] = WHAT.sub("", replies[index])
        if options and CHOOSE in replies[index] and index != shown:
            replies[index] = replies[index].replace(CHOOSE, "")
    if owner >= 0 and not question and not stopped:
        replies.append(replies.pop(owner))
    if late and not stopped:
        replies.append(TOO_MANY)
    return "\n".join([*once(replies), *([question] if question else [])])
