# Release notes

## A project that stands on its own

- The home page opens with an animated street stall. A girl asks Genie in Hindi for ₹200 worth of samosas. Genie has none and offers pani puri, which one tap finds on the real menu. **Hear them** reads both lines aloud. The scene stays still when reduced motion is on.
- “₹200 worth of” wording, such as “दो सौ के समोसे” or “do sau ke samose”, sets a ₹200 limit. Before, the amount was ignored and the closest match could cost more.
- The conversation tests are now [checks](checks), with a short guide to running them.
- One message can ask for several things, such as “clear my cart, show me chowmein and tell me my order status”. Before, only the first was done. Each request is done in order. Allergies are noted first and a checkout review comes last. A message with several requests never places an order. If one step fails, Genie stops and says the rest is not done.
- “Show me pizza and biryani” shows both, with one numbering across all the dishes on screen.
- “Chowmein” finds noodles, in Latin and Hindi script.
- Loading dots appear on the button that was pressed, such as **Try a demo account**, not always on **Sign in**.
- The demo video shows the current design on the live site, from a first request to a placed order.
- Test tokens come from `POST /api/test-token`. The earlier address still works.

## Messages in one place

- Errors, confirmations and voice problems appear as toasts at the top of the screen, above any open cart, orders or sign-in window. They pause under the pointer, can be dismissed, and never repeat. Removing a dish offers Undo there, also from the chat cart.
- Notes about the page itself, such as an allergy our menus don’t label, stay where they apply. A cart, menu or order list that didn’t load has its own retry.

## One loader you can play with

- Genie's bowl is the loading screen everywhere: opening the site, the menu, the cart, orders, tools, assistant sign-in and each chat reply. It leans towards the pointer, and a tap or key press tosses in an ingredient. Buttons that are working show matching bubbles. A quick answer does not flash it, and it stays still when reduced motion is on.

## Everything by talking to Genie

- Genie finds restaurants by name, cuisine, dish or rating, opens a menu, and adds from it. “Is Dosa Cafe open” used to add a dosa.
- It lists past orders, repeats a whole order, explains each delivery stage, and changes the delivery address, city and budget. An address asked for at checkout can be spoken. Saved diet and allergies still change only in Profile, because a misheard word there could be unsafe.
- “Card” is understood and shown as “cart”, in English and Hindi. Close mishearings of dishes are corrected, and Genie says what it heard and what it took it to mean. Sentences that rule food out are never corrected, and a correction can never confirm an order.
- A name with an unknown word gets suggestions instead of the nearest dish. “Add idli to my cart” adds idli instead of showing the cart.
- After adding a dish without a quantity, Genie asks how many. Reply by voice, by typing or with a button.
- A spoken message gets a spoken reply, also outside Table Talk. Asking for the cart, orders or menu no longer ends Table Talk.
- Changing words show that Genie is working. They stay still when reduced motion is on.

## The right dish, the bill, and deleting chats

- Every word in a dish name is now known, in Latin and Hindi script. “पानी पुरी” added Bhel Puri, because only “puri” was recognized. In a check of all 46 dishes, 27 of 140 requests added the wrong dish or quantity. Now none do.
- A size said with a dish, such as “combo”, is used when the restaurant has it.
- “कितना हुआ मेरा टोटल बिल” shows the bill. Common Hindi questions about delivery time, the menu, restaurants, payment and help are understood.
- Asking what a dish costs no longer adds it to the cart.
- Chats can be deleted one at a time or all together. They are removed from the database. Orders and saved preferences stay.

## Table Talk in Hindi

| Problem | Now |
| --- | --- |
| Hindi speech was heard as English on devices set to English | The first use asks for Hindi / Hinglish or English. A button in the message box changes it at any time |
| Genie answered its own voice | The microphone is off while Genie speaks. The last words of a reply carried by the room are ignored. Tap the microphone to interrupt |
| Unsure words ended the conversation | An unsure dish request is sent, and an unsure answer to an order question is asked again. An order still needs a clear phrase |
| Phones that repeat the sentence so far repeated it in the order | Only the full sentence is kept |
| Live words and the End button were above the message box | Words appear in the message box, and the Table Talk button also ends it |

Dish names, numbers and common English words in Hindi script are now understood: “दो मसाला डोसा” adds two, and “तीन सौ के अंदर” sets a ₹300 limit.

## Blocked font

The build embedded one small font file in the CSS, which the security policy blocked, leaving an error in the browser console on every page. Fonts are now always separate files.

## Database connections under load

Each serverless copy kept its database connections while idle, so a burst of visitors could use them all and leave later requests failing. Simultaneous first requests to a new copy also created several pools and left the spare ones open. Each copy now has one pool, requests reuse its connections while they run, and all are closed when the copy goes idle. A full database is retried for a few seconds. In a local test with eight copies sharing 15 connections, a burst of 48 requests went from 18 failures to none.

## Full audit

Every page, API route, assistant tool and chat action was tested with valid, invalid and hostile input. Fixed:

- Chat cart edits. “Remove one” of three now leaves two. “Vada pav hatao” removes instead of adding. “Rasmalai instead” and “swap it for gulab jamun” swap in the named dish. Zero, negative and 100 or more portions get a question instead of a silent 1.
- Chat answers questions about payment, refunds, cities and people, finds the cheapest dish, and reads more Hindi dish names.
- Vegetarian Chinese dishes no longer show a photo with egg and prawns.
- The menu warns when the city being browsed is not the delivery city, where every Add would fail.
- Menu search matches words in any order, and cuisines.
- Taste preferences list the cuisines the menus carry.
- The dish window says “No listed allergens” like the card, instead of “unavailable”.
- Sesame is never labelled on the official menus, so it is treated like any other allergy that cannot be checked.
- A city without restaurants cannot be saved, and text the database cannot store returns 422 instead of 500.
- The tracking button stays in view after an order in chat.

## An allergy entry could block every dish

The profile had a free-text box for allergies. Typing “None”, or several allergies in one entry, saved a name the menus don't know, and Genie then refused every dish without saying why. Those entries are now read as meant, including in profiles saved earlier. The box is now a set of choices that match the menu labels. An allergy the menus don't label still blocks food, and the menu, cart, chat and MCP search now name it and say how to change it.

## Search by kind of food, clearer architecture notes

Assistants that search “chinese”, “dessert” or “South Indian” now get matching restaurants. Before, the search looked only at dish and restaurant names and came back empty. An empty result now explains what to relax and never suggests dropping an allergy or diet.

The architecture notes gained a data model, trade-offs and the sign-in flow for assistants.

## Cart buttons in ChatGPT

Tools now say which ones a button on an assistant's card may use. Browsing and cart changes are allowed. Approving, placing and cancelling an order stay in the conversation.

## Connect ChatGPT, Claude and other assistants

Assistants can now sign in with OAuth. Paste the MCP address, sign in to Genie and choose Allow. Tokens still work for scripts. Tools now say whether they only read or can change something, so assistants know when to ask first.

## Clearer emphasis

"Genie" and the three languages stand out on the home page, and the chat's first screen names the languages too. Prices, the delivery address, the order total and the time left are easier to spot. A price in the side cart no longer breaks across two lines.

## Hidden scroll bars

Scroll bars are hidden on every page. Wheel, touch and keyboard scrolling work as before, and sideways rows can be dragged with a mouse.

## Home and menu

The home page is now at `/` for everyone, signed in or not. The dashboard is gone: the menu lives at `/menu`, and the old `/dashboard`, `/home` and `/explore` links open it. Navigation is down to Ask Genie and Menu.

## A mango and beetroot look

The site has a new design: mango yellow and beetroot pink in place of green, round plates of food, softer shapes and rounded Baloo 2 headings. The home page now starts with food and offers cuisines the menu has; choosing one asks Genie straight away. On phones, every signed-in page has one header row and a tab bar with icons, and the filters scroll sideways. Dashboard is marked as the current page when you are on it. Light and dark themes both changed.

## A second model provider

Groq can now answer when Gemini is out of quota, down or returns something unusable, and `PRIMARY_MODEL` chooses which goes first. Both models fill in the same constraints, and the same rules check them. If both fail, the rules parser answers. Set `GROQ_API_KEY` to turn it on.

## Table Talk, and a dashboard that opens directly

Hands-free is now **Table Talk**. It closed after about two seconds on phones whose speech engine ends quiet sessions early, or after any brief microphone fault. It now reconnects and waits 90 seconds in a quiet room. Unclear words can continue a conversation but can never approve or place an order.

Opening the dashboard no longer reloads the site or shows the public home page while the session is checked.

Profile now has named groups, switches that say what they do, and separate rows for signing out and deleting data. Technical details moved to the developer page.

## One restaurant per order, and a clearer chat

| Before | Now |
| --- | --- |
| “Can you please add the option one and the card” (a misheard “cart”) added nothing | A shown dish can be picked by position or name in English, Hindi and Hinglish |
| Options expired after one more message | They stay available until the next search |
| Picking a dish from a second restaurant failed with a general message | Genie names both restaurants and asks whether to switch or keep. “Yes” alone does neither |
| “Suggest something else” asked a question | It shows dishes not seen yet, from the cart’s restaurant if there is one |
| Chat showed tool names and the model | It shows plain steps. Technical details are an opt-in setting |
| On phones Genie could interrupt itself and reject “add it” as its own voice | Only words that are not in the reply stop playback. Order approval keeps the strict check |

If a switch fails, the old cart is restored. On phones the conversation fills the screen and the page no longer scrolls behind it. Every reply has copy, read aloud and edit buttons.

## Natural read-aloud

Replies are read as sentences with pauses: “2 Masala Dosa, 272 rupees, 19 minutes” instead of the symbols on screen. The app picks the most natural voice on the device, preferring Indian English and Hindi. It uses the browser’s own speech, so it needs no key or model quota. Quality depends on the voices installed.

## Order-ticket theme

The web app now looks like what it does: a kitchen order ticket that waits for approval. Colours are leaf green and turmeric, and type is Anek, which covers Latin and Devanagari. The landing page shows three example requests as tickets, listing only the limits the rules parser reads from each sentence. Choosing one carries it into chat after sign-in. A “Waiting for your yes” stamp marks every pending review.

## Conversation audit

Found by using the app as a customer, in rules mode on the v1 menu.

| Before | Now |
| --- | --- |
| “I am allergic to milk”, then “order dal” added a dairy dish | Restrictions stated in chat are saved at once and outlive the cart |
| “I’m allergic to mustard” was ignored | Allergens that the menu does not label block every dish, with an explanation |
| An allergy stated after adding a dish did not stop checkout | The cart is checked again at review |
| “I don’t want paneer” added paneer, and “nothing spicy” added a spice 5 dish | Negation is read in English, Hindi and Hinglish |
| “200 ke andar” added a ₹272 dish. “Half an hour”, “three hundred” and “1k” were lost or misread | More spoken amounts and times are read as limits |
| “Cancel my order” and “where is my order” were not understood | Both use the existing MCP tools |
| Typing “place order” at the final step discarded the review | It confirms the order, but never a separate amount approval. “Ok” asks again |
| “2 masala dosas and 1 idli” found nothing | All dishes come from one restaurant, or Genie says it cannot |
| A missing dish ended the conversation | Genie offers the closest dishes that pass every limit |
| Tool calls were two levels deep and the cart panel was read-only | Calls and inputs are visible, and the cart panel is editable |
| “Chicken biryani for two” sometimes ended in “No matching dish”, because the model can add a cuisine or limit nobody asked for | A model-only cuisine, budget or delivery time is dropped when the message does not support it |
| Importing the catalogue during live traffic could deadlock with a cart write | Both lock restaurants before dishes |
| A test token needed a budget | `budget` defaults to ₹500 for test tokens only |

Documentation links pointed to a different Vercel project. They now use the deployment of this repository, https://twiggy-genie-ag08.vercel.app.

MCP `search_restaurants` and `get_menu` also accept `exclude_allergens` and `max_spice`, so external assistants can enforce a stated allergy on the server.

## 22 December 2026

| Phase | Change in release order |
| --- | --- |
| [28](https://github.com/theayushgupta08/twiggy-genie/pull/28) | Landing page, shared bowl logo and protected app entry |
| [29](https://github.com/theayushgupta08/twiggy-genie/pull/29) | Return after sign-in, onboarding and account routes |
| [32](https://github.com/theayushgupta08/twiggy-genie/pull/30) | Separate add-more and checkout decisions |
| [36](https://github.com/theayushgupta08/twiggy-genie/pull/31) | Safe error messages and readable tool details |
| [30](https://github.com/theayushgupta08/twiggy-genie/pull/32) | Animated Genie, minimisation and double-Space shortcut |
| [31](https://github.com/theayushgupta08/twiggy-genie/pull/33) | Hands-free commands with explicit voice checkout |
| [33](https://github.com/theayushgupta08/twiggy-genie/pull/34) | Five animated order stages and persistent tracking |
| [34](https://github.com/theayushgupta08/twiggy-genie/pull/35) | Installable app, offline fallback and optional delivery alerts |
| [35](https://github.com/theayushgupta08/twiggy-genie/pull/36) | Restaurant links, cart undo and switching safeguards |
| [37](https://github.com/theayushgupta08/twiggy-genie/pull/37) | Consistent theme, reading and motion preferences |
| [38](https://github.com/theayushgupta08/twiggy-genie/pull/38) | Mood shortcuts, anonymous group totals and readiness |
| [39](https://github.com/theayushgupta08/twiggy-genie/pull/39) | Web component and React wrapper |
| [40](https://github.com/theayushgupta08/twiggy-genie/pull/40) | Browser regressions, delivery checks |

## 21 December 2026

| Phase | User-facing change |
| --- | --- |
| [16](https://github.com/theayushgupta08/twiggy-genie/pull/16) | Mumbai deployment, public catalogue caching and a latency probe |
| [17](https://github.com/theayushgupta08/twiggy-genie/pull/17) | Responsive light and dark themes, keyboard focus and loading states |
| [18](https://github.com/theayushgupta08/twiggy-genie/pull/18) | Restaurant menus, filters, dish details and device favourites |
| [19](https://github.com/theayushgupta08/twiggy-genie/pull/19) | Ranked chat suggestions and cart previews |
| [20](https://github.com/theayushgupta08/twiggy-genie/pull/20) | Optional preference memory and follow-up edits |
| [21](https://github.com/theayushgupta08/twiggy-genie/pull/21) | Session controls, demo deletion and optional provider integrations |
| [22](https://github.com/theayushgupta08/twiggy-genie/pull/22) | Simulated route, ratings, reordering and shared-cart refresh |
| [23](https://github.com/theayushgupta08/twiggy-genie/pull/23) | Retry protection, request IDs, throttling and cleanup |
| [24](https://github.com/theayushgupta08/twiggy-genie/pull/24) | Expanded synthetic runner and searchable live sample |
| [25](https://github.com/theayushgupta08/twiggy-genie/pull/25) | MCP connection guide, schema browser, CI report and browser checks |
