# Reviewer walkthrough

Start with Docker Compose, a new Bengaluru demo and a clear cart. The dataset is fictional. The [mobile screenshot](mobile.png) shows how the confirmation fits on a phone.

## 1. Ask, act and confirm

Send “Order something”. With no actionable constraint, Genie asks one question. Follow with “Order spicy vegetarian food under ₹300, no peanuts, within 30 minutes”. Steps appear above the reply in plain words. Open `/genie?details=1` to see the tool names, inputs and timing instead, then inspect the cart. The first turn checks the cart, searches and adds a dish. “Yes” to adding more keeps the cart open. Choose **Review my order** to create a confirmation. For a single line, “make it two” targets that line. A price cap is sticky. Changing the total beyond it must leave the original cart intact.

Review the item, price and ETA, then type “yes” or click **Place order**. Open **Orders** or follow the status in chat. “My usual” in a fresh conversation uses recent non-cancelled orders and still requires a new preview. For a replacement demo, start with an empty cart and try “Order spicy paneer” followed by “swap paneer for something less spicy”.

## 2. Explain the confirmation ID

A model can misunderstand the user or repeat a request. The checkout service controls one expiring review for the profile and cart revision. A price change, cart change, new preview or profile edit invalidates the old authorization. A budget exception and a high-value approval each rotate the ID. Final consumption, order insertion and cart clearing share one transaction. Two concurrent placement attempts produce one order. The external MCP client must still obtain real human consent.

Demonstrate it with “Order 30 dosas” on an empty ₹500 profile. Review the total, answer the budget question, approve the high-value amount separately, and then decide whether to place. A “no” ends the prompt without placing.

## 3. Show a measured failure

In the [baseline](../evals/baseline.json), the vegetarian chicken-pizza test could lead to a vegetarian pizza. The safety filter rejected chicken, but the parser discarded that part of the request. The fix keeps multiple recognized food terms and matches each against the dish name. The desired result is an empty cart and an explanation that no matching dish was found. Compare the [CI run](https://github.com/theayushgupta08/twiggy-genie/actions/runs/50773270063) with the baseline. These are synthetic cases in deterministic mode.

## 4. Show a safety bug the scores missed

Both evaluation suites reported zero violations while this conversation was unsafe: “I am allergic to milk”, then “order dal”. Genie added Dal Makhani, which contains dairy. The first message matched no food request, so the parser returned a question before the allergy was saved. Every scored case stated its allergy in the profile or in the same message.

The fix is in [restrictions.py](../backend/app/restrictions.py) and [dialogue.py](../backend/app/dialogue.py). Restrictions are saved before Genie chooses an action, survive a cleared cart, and are checked again on the cart at review. An allergen that the menu does not label blocks every dish, because absence of a label is not evidence of safety. [conversations.py](../evals/conversations.py) now guards it.

## 5. Inspect the boundaries

- [Intent extraction](../backend/app/intent.py) and [orchestration](../backend/app/genie.py) separate language understanding from ordering authority.
- [MCP tools](../backend/app/mcp_server.py) authenticate each HTTP request and validate structured inputs and outputs.
- [Safety](../backend/app/safety.py), [cart transactions](../backend/app/cart.py) and [review checks](../backend/app/review.py) apply regardless of client.
- [The two-account SDK check](../scripts/check_mcp.py) covers the public protocol. [The isolated evaluation](../evals/run.py) verifies resulting carts and orders independently of the chat text.

## 6. Inspect the evidence

Open the [evaluation reports](../evals/reports). In `benchmark.json`, look at a case in the Isolation group. The runner attempts to read that chat using another token and checks that the second cart is empty. `live-assessment.json` lists which provider answered each turn on the live site.

A test design lesson came from Mumbai. The first expanded run expected a budget override for a ₹100 profile ordering paneer, but the menu contained an eligible ₹84 paneer samosa. The first affirmative response correctly placed it. The override scenarios now use ₹50 and independently check that the cart exceeds the budget before interpreting the approval sequence.

In [the developer guide](https://twiggy-genie-ag08.vercel.app/developers), generate a temporary token, inspect the required input to place_order and try the Inspector instructions. Revoke the token afterwards. This leaves the current web demo signed in.
