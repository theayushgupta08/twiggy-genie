# Twiggy Genie

[Try the live app](https://twiggy-genie-ag08.vercel.app/) · [Connect MCP](https://twiggy-genie-ag08.vercel.app/developers) · [70-second demo](docs/demo.mp4)

Order a demo meal through a web conversation, or from ChatGPT, Claude and other MCP clients that support Streamable HTTP with OAuth sign-in or bearer tokens. The React app and external assistants share 14 authenticated tools backed by FastAPI and PostgreSQL. No payment or delivery is real.

[Architecture](ARCHITECTURE.md) · [Deployment](DEPLOYMENT.md) · [Conversation checks](checks/README.md) · [CI](https://github.com/theayushgupta08/twiggy-genie/actions)

[Guided tour](docs/TOUR.md) · [Mobile view](docs/mobile.png)

![The Twiggy Genie landing page: plates of food on a mango background, with cuisines to choose from](docs/landing.png)

![A vegetarian meal preview in Genie with a cart and explicit confirmation](docs/chat.png)

## Test logins

No password is shared, because every login creates its own isolated profile.

| Who | How to sign in | Lasts |
| --- | --- | --- |
| Visitor in a browser | **Sign in → Try a demo account**. No email needed. Starts as a vegetarian in Bengaluru with a ₹500 budget. | 1 hour |
| MCP client or automated test | `POST /api/test-token` with a profile, or **Generate test token** on [Connect MCP](https://twiggy-genie-ag08.vercel.app/developers). `budget` defaults to ₹500 and `allergens` to none. | 24 hours |
| Returning user | **Sign in → Create account** with an email and password. | 12 hours, or 7 days with remember-me |

## Feature status

| Area | Status | Where to check |
| --- | --- | --- |
| Commerce API: restaurants, menus, carts, orders, status simulator | Working | [API tests](backend/tests) |
| Twiggy v1 data with original IDs | Working. 120 restaurants, 3,000 dishes | `GET /api/restaurants/R001/menu` |
| Remote MCP server: Streamable HTTP, bearer token per user, 14 tools | Working | [SDK check](scripts/check_mcp.py) |
| Genie chat: streamed replies, visible steps for every tool call, live editable cart | Working | `/genie` |
| Consent: preview, separate budget and above-₹2,000 approvals, single-use confirmation | Working | [Review tests](backend/tests/test_review.py) |
| Diet and allergy rules, including ones stated only in chat | Working. Relies on menu labels | [Dialogue tests](backend/tests/test_dialogue.py) |
| English, Hindi and Hinglish requests | Partial. Common phrases only. Some replies stay in English | [Conversation checks](checks/conversations.py) |
| Voice, delivery alerts, group orders, embeddable widget | Working where the browser supports them | [Tour](docs/TOUR.md) |
| OAuth sign-in for MCP clients: discovery, open registration, PKCE, consent page | Working with the official MCP SDK client | [OAuth check](scripts/check_oauth.py), [tests](backend/tests/test_oauth.py) |
| Payments, real delivery, address geocoding | Out of scope. ETAs use the city centre | |

## AI usage log

| Tool | Used for | How the result was checked |
| --- | --- | --- |
| OpenAI Codex | Initial build: API, MCP server, chat, web app, tests and documentation | Unit tests, CI, MCP SDK check, order journeys |
| Claude Code | End-to-end audit, conversation and allergy fixes, visual redesign, Table Talk voice mode, OAuth sign-in for assistants, Groq support, database and loading speed fixes, loaders and notifications, demo video, documentation | Backend and frontend unit tests, browser and voice checks, 200 order journeys, 16 multi-turn conversations, MCP and OAuth checks, then a check on the live site |
| Groq and Gemini (runtime, optional) | Extract dish, budget, diet and time from a message. The live site tries Groq first, then Gemini, then built-in rules | Output is schema-checked. Models cannot select tools, approve amounts or place orders |

Conversations that went wrong and what changed are recorded in the [release notes](CHANGELOG.md).

## Explore the app

- [Home](https://twiggy-genie-ag08.vercel.app/) is the starting point, signed in or not. On desktop, Genie has recent chats on the left and your cart and preferences on the right. On mobile, switch between Chats, Genie and Cart.
- [Ask Genie](https://twiggy-genie-ag08.vercel.app/genie) for a meal or try **Surprise me** for a shortlist that leaves your cart unchanged.
- [Browse the menu](https://twiggy-genie-ag08.vercel.app/menu), filter by cuisine and delivery time, save a favourite or undo a cart removal.
- [Open Orders](https://twiggy-genie-ag08.vercel.app/orders) to follow the kitchen and rider. Choose **Notify me about deliveries** for optional updates outside Orders. Delivery depends on browser permissions and function availability. See [device setup](DEPLOYMENT.md#install-and-check-notifications).
- Open **Profile → Make it easier to see** for larger text, stronger colours or fewer animations. **Install Twiggy** offers browser-specific installation instructions.
- [Try the widget](https://twiggy-genie-ag08.vercel.app/developers#widget) with the same signed-in account. [Integrate it](docs/WIDGET.md) using a web component or React. Third-party inline chat requires a host authentication adapter.

## Try a conversation

1. Visit the live app or start the local stack below. Open **Sign in → Try a demo account**.
2. Ask “Order spicy vegetarian food under ₹300, no peanuts, within 30 minutes.” Each MCP tool call appears above the reply in plain words, such as “Found matching dishes”. Developers can open `/genie?details=1`, or turn on **Technical details in chat** on the [developer page](https://twiggy-genie-ag08.vercel.app/developers), to see tool names, exact inputs, timing and the model. The cart beside the chat updates as tools run and can be edited there.
3. Try “make it two”. The total must stay under ₹300. If Genie refuses the edit, ask for “preview” to review the original cart again.
4. Choose **Review my order** or say “no” when asked about adding more. “Yes” at this shopping prompt keeps the cart open. If prompted, type a delivery address and choose **Save and review**. Use a fictional address for demos. Say “yes” to the separate checkout question only after reviewing the dish, amount and ETA. Follow status changes in chat or open **Orders** to cancel before preparation. Start a new chat and try “my usual” after a non-cancelled single-item order.

Also try “I’m allergic to milk” followed by “order dal”, “order 2 masala dosas and 1 idli”, “what’s in it?”, and “cancel my order” after placing one. An allergy or diet stated in chat applies until you start a new chat. If the menu does not label an allergen, such as mustard, Genie declines instead of guessing.

Try “Mujhe paneer chahiye” or “मुझे दो समोसे चाहिए”. Genie recognizes common English, Hindi and Hinglish ordering phrases. Some errors and all navigation remain in English. Press Space twice outside a form field or use **Ask Genie**. Browsers listen in one language at a time, so the first use of voice asks for **हिंदी / Hinglish** or **English**. The **हिं / EN** button in the message box switches at any time. Typing replaces the waveform with **Send**. Choose the microphone **Speak** for one request or **Table Talk** for a spoken conversation that listens again after each reply. The microphone is off while Genie speaks, so it cannot hear itself. Tap the microphone to interrupt a reply. Words appear in the message box as your browser recognizes them. Pause for about 1.8 seconds after the final words, or tap **Send**. The Table Talk button becomes **End** and cancels unsent speech. Try “show my cart”, “review my order” and “place order”. Voice checkout requires an explicit phrase with sufficient recognition confidence. A spoken “yes” alone cannot place the order. Under every reply are buttons to copy it, read it aloud and edit the message that led to it. **Share** appears where the browser supports it. Voice support depends on browser permissions and installed voices. Suggestion cards vary by time in India.

To share, expand **Group order** in the cart sidebar. Create an invite and copy the link privately. A signed-in friend can open it and contribute from **Menu**. Use the same city and restaurant. Choose **I’m done** to signal readiness. The host sees anonymous guest totals and a separate live cart. Totals show what each guest added before any host edits. Only the host reviews and approves checkout. Clear the cart or select **Stop sharing** to invalidate the invite.

In **Menu**, select a restaurant to see its menu or a dish to inspect allergens and choose a quantity. Hearts and delivery ratings are saved locally on this device. In chat, preference memory is optional and can be cleared. Saved tastes affect ranking only after dietary and allergen checks. In **Orders**, reordering requires an empty cart and another review.

## Run locally

With Docker Compose v2 installed, run from the repository root.

```sh
docker compose up --build
```

Open [the menu](http://localhost:5173), [API documentation](http://localhost:8000/docs) or [the health check](http://localhost:8000/api/health). Stop the services with `docker compose down`. Compose starts a private PostgreSQL 17 instance, applies migrations and loads the Twiggy v1 catalogue at API startup. Local-only database credentials are built into Compose. No cloud services are required.

### Optional Gemini extraction

Export `GEMINI_API_KEY` in the shell before starting Compose. Optionally set `GEMINI_MODEL` to a free-tier model with function calling. Add `GROQ_API_KEY` for a second free provider: Groq is tried when Gemini is out of quota, down or returns something unusable. Set `PRIMARY_MODEL=groq` to reverse the order. With no key, or when both fail, the deterministic parser works offline. The provider label, shown with technical details on, distinguishes the configured model, rules and rules-fallback. Only user message text goes to the model for constraint extraction. Keep personal information out of chats. Rules handle purchasing consent even with Gemini enabled.

### Development without Docker

Install Python 3.12, [uv](https://docs.astral.sh/uv/), and Node.js 24. Create a dedicated empty PostgreSQL database for the application. Set `DATABASE_URL` in the backend shell to its SQLAlchemy URL (`postgresql+psycopg://USER:PASSWORD@HOST:5432/DATABASE`). Use two terminals from the repository root.

```sh
cd backend
uv sync --locked
uv run alembic upgrade head
uv run python -m app.seed --input app/v1
COOKIE_SECURE=false uv run uvicorn app.main:app --reload
```

```sh
cd frontend
npm ci
npm test
npm run build
npm run dev
```

## Accounts

Open **Sign in** to create an account, sign in or try a fresh one-hour demo. **Profile** edits delivery city, address, diet, allergens and budget. Browsing stays public. Member sessions last 12 hours by default or seven days with remember-me. You can sign out across devices. Demo users can delete their own test profiles. Email delivery, Google login and member deletion depend on operator configuration.

Docker Compose starts local Supabase Auth with email auto-confirmation. Use fictional addresses only. To run the local authentication smoke test against the running stack, use `cd backend && uv run python ../scripts/check_auth.py`. The script creates an isolated test member.

For a standalone backend, email login needs `SUPABASE_AUTH_URL=https://<project-ref>.supabase.co/auth/v1` and the project's `SUPABASE_PUBLISHABLE_KEY`. Keep `DATABASE_URL` server-side. Set `COOKIE_SECURE=false` only for local HTTP. With email confirmation enabled, confirm the message before signing in. Demo and test token access work without an Auth service. Never deploy the development Compose credentials.

## Test tokens

Each request creates a fresh profile with a 24-hour token. Supported diets are `veg`, `jain`, `eggetarian` and `nonveg`. Budget is a positive whole number of rupees.

```sh
TOKEN=$(curl -fsS http://localhost:8000/api/test-token \
  -H 'Content-Type: application/json' \
  -d '{"diet":"veg","allergens":["peanuts"],"city":"Bengaluru","budget":500}' \
  | python -c 'import json,sys; print(json.load(sys.stdin)["token"])')
curl -fsS http://localhost:8000/api/profile -H "Authorization: Bearer $TOKEN"
```

The token endpoint returns `{"token":"..."}`. Use this bearer token for Streamable HTTP at `/mcp`. Use `PUT /api/profile` for a complete replacement and `POST /api/auth/logout` to revoke the current token.

## Connect an MCP client

Give the assistant `https://twiggy-genie-ag08.vercel.app/mcp` and sign in when it opens Genie. The [developer page](https://twiggy-genie-ag08.vercel.app/developers) has steps for ChatGPT, Claude, Gemini CLI and Cursor.

How sign-in works:

- A request without a valid token gets a 401 that points to `/.well-known/oauth-protected-resource/mcp`. The client then registers itself, opens `/connect` and exchanges a code using PKCE.
- Registration stores nothing. The client ID carries the app's name and a fingerprint of each redirect address. Only HTTPS, loopback and Cursor addresses are accepted. The consent page shows where the person will be sent, because any app can choose its own name.
- Codes last two minutes and work once. A connected app's token opens `/mcp` and nothing else. It lasts 12 hours and renews for up to 60 days between uses. Demo connections end within a day.
- **Sign out everywhere** in Profile disconnects every assistant.

To try it on a local stack, use `http://localhost:5173/mcp`.

### Use a token instead

Start Compose and get `TOKEN` using the commands above. In a client that supports custom bearer headers, choose Streamable HTTP, point it at `http://127.0.0.1:8000/mcp` and send `Authorization: Bearer <token>` on every request. Use the API port directly. The browser session cookie is insufficient.

Try the official Inspector CLI with Node 24.

```sh
npx -y @modelcontextprotocol/inspector@2.20.0 --cli http://127.0.0.1:8000/mcp \
  --transport http --method tools/list --header "Authorization: Bearer $TOKEN"
npx -y @modelcontextprotocol/inspector@2.20.0 --cli http://127.0.0.1:8000/mcp \
  --transport http --method tools/call --tool-name view_cart --header "Authorization: Bearer $TOKEN"
```

To run the full two-user Python SDK check against the running stack, run `cd backend && uv run --locked python ../scripts/check_mcp.py`. The check creates fresh profiles, places and cancels a simulated order, and verifies isolation, replay protection and revocation. Set `TWIGGY_URL` to change the base URL.

| Tool | Inputs and behavior |
|---|---|
| `search_restaurants` | Defaults to the profile city. `q` is a dish or restaurant name. A kind of food such as “chinese” or “dessert” also works. Read `note` when it is present. Try `{"veg":true,"max_price":299,"max_eta":30,"min_spice":3,"exclude_allergens":["peanut"]}`. `max_spice` is also available. Each restaurant includes up to three matching dishes. Use limit and offset for paging. |
| `get_menu` | Pass restaurant_id and optional filters for the full eligible selection. |
| `add_to_cart` | Pass item_id from a dish's id field, quantity and optional max_total_inr. |
| `view_cart` | No arguments. Returns quantities, totals, ETA and safety warnings. |
| `update_cart` | Pass item_id and absolute quantity. |
| `swap_cart_item` | Pass replace_id, item_id and quantity to validate and replace one line atomically. |
| `remove_from_cart` | Pass item_id. |
| `clear_cart` | No arguments. Removes all lines. |
| `preview_order` | No arguments. Show the returned cart and total to the user. |
| `approve_order` | After explicit approval, send confirmation_id and approve equal to the pending step. Repeat with the replacement ID if a second approval is needed. |
| `place_order` | After final user consent, send the latest confirmation_id. Returns order_id and status. |
| `track_order` | Pass order_id for the current stage and original cart snapshot. |
| `get_order_history` | Retrieve the five most recent orders for the current profile. |
| `cancel_order` | Pass order_id before preparation starts. |

The simulator advances every 30 seconds from PLACED through ACCEPTED, PREPARING and OUT_FOR_DELIVERY to DELIVERED. Cancellation is available for the first 60 seconds. No payment or real delivery occurs. The same operations use `POST /api/orders`, `GET /api/orders/{order_id}` and `POST /api/orders/{order_id}/cancel`.

For hosting, serve the backend over HTTPS and set `MCP_HOSTS` to the public hostname and `MCP_ORIGINS` to allowed browser origins, each comma-separated. Defaults are local. Native clients can omit Origin. The runtime must support Streamable HTTP. The adapter also handles hosts that omit ASGI lifespan.

## Menu data

The [Twiggy v1 files](backend/app/v1) contain 120 restaurants in six cities and 3,000 dishes. The public catalogue returns `source: twiggy_v1`. Try [R001](https://twiggy-genie-ag08.vercel.app/api/restaurants/R001/menu) and look for D0001, Mysore Masala Dosa at ₹343. Nine restaurants are closed. Raw descriptions, including embedded instructions, stay out of menu responses and model inputs. Photos illustrate food categories.

From `backend/`, use `uv run python -m app.seed --input app/v1` on a migrated database. The importer also accepts the extracted v1 directory or a directory containing only its two CSV files. It preserves old carts and receipts. Legacy dishes are unavailable for new orders. Clear an old cart to switch menus.

`GET /api/catalogue?city=Pune` returns one city with 500 items. The default city is Bengaluru. The frontend displays 12 results at a time and searches the entire selected city.

### Synthetic regression suite

Use a separate empty migrated database for synthetic fixtures and backend regression tests. Run from `backend/` and use `uv run python -m pytest -q` after seeding.

```sh
# Regenerate the tracked snapshots without accessing PostgreSQL
uv run python -m app.seed --export ../data/synthetic
# Load the same generated data directly
uv run python -m app.seed
# Alternatively import the checked-in snapshots
uv run python -m app.seed --input ../data/synthetic
```

The loader also accepts a JSON file containing `restaurants` and `dishes` arrays with the CSV field names. Use native arrays for allergens in JSON. CSV stores them as JSON strings. The loader validates the synthetic format and counts.

## Commerce API

Browse without credentials. All filters apply together to each returned dish. Prices and times use inclusive maximums. The web shortcut “Under ₹300” uses a strict limit of ₹299.

- `GET /api/restaurants?city=Pune&cuisine=North%20Indian&veg=true&max_price=299&min_rating=4&max_eta=30&open_only=true` groups matching dishes by restaurant.
- `GET /api/restaurants/R001/menu` lists one menu including availability. Add `q`, `jain`, `min_spice` or the same filters except city.
- `GET /api/catalogue` exposes a flat list and available cities. Pass both `latitude` and `longitude` to any discovery endpoint for a custom destination. The default is the city centre.

Use the test token above to try a vegetarian cart in Bengaluru. The web app also supports these operations through the signed-in session.

```sh
CART=http://localhost:8000/api/cart
curl -fsS -H "Authorization: Bearer $TOKEN" "$CART/items" -H 'Content-Type: application/json' -d '{"item_id":"D0001","quantity":1}'
curl -fsS -H "Authorization: Bearer $TOKEN" -X PATCH "$CART/items/D0001" -H 'Content-Type: application/json' -d '{"quantity":2}'
curl -fsS -H "Authorization: Bearer $TOKEN" "$CART"
curl -fsS -H "Authorization: Bearer $TOKEN" -X DELETE "$CART/items/D0001"
curl -fsS -H "Authorization: Bearer $TOKEN" -X DELETE "$CART"
```

POST adds to the quantity. PATCH sets it to an integer from 1 to 99. DELETE removes one line or clears the cart. Each response includes the updated total in whole rupees. The menu has no extra fees. Exceeding a saved budget produces a warning. No order or payment is created.

## Safety and checkout review

For a local demonstration, sign into a new demo, open Chaat Hub 1 and add seven Mysore Masala Dosa at ₹343 each. Select **Preview order**. The ₹2,401 total exceeds the default ₹500 budget and the ₹2,000 high-value threshold. Approve the budget exception first, then confirm the total separately. Only the final Place order button places a simulated order.

- A cart add or quantity update can include `max_total_inr`. This inclusive cap applies to the entire cart. Later writes can tighten it. Omitting it or sending a higher number cannot raise it. Removing the last item resets it.
- An authenticated `POST /api/checkout/preview` returns the cart, `confirmation_id`, `expires_at` and `required_approval`. Only one review per profile remains current.
- When an extra approval is required, show the amount and ask the user. Only after consent, send `POST /api/checkout/approve` with `{"confirmation_id":"<current id>","approve":"above_budget"}` or the requested `high_value` step. Each response replaces the ID without extending the five-minute window.
- A null `required_approval` means no extra spending approval is pending. Ask for final consent before calling place_order. Treat a 409 as a reason to recheck the cart and obtain a fresh preview.

Run `uv run python -m pytest -q tests/test_safety.py tests/test_review.py` in the configured backend to check the fixture policies and review lifecycle. The fixture labels and alias list cannot establish real-world food safety.

## Conversation checks

Three suites order food through the chat API and check the real cart and order history after every turn: everyday requests, conversations that once lost a limit, and whole orders in six cities. CI runs all of them. See [how to run them](checks/README.md).

## Limits

The rule parser has a bounded vocabulary, and model availability depends on project quota. A dish the menu doesn't have gets the closest safe choices instead. Distances are approximate and the delivery route is simulated. The public demo runs on free Vercel and Supabase plans, with no uptime guarantee. See the [deployment guide](DEPLOYMENT.md).

## Engineering notes

[Release history](CHANGELOG.md) · [Security and privacy](SECURITY.md) · [Contributing](CONTRIBUTING.md) · [Troubleshooting](docs/TROUBLESHOOTING.md)

## Image sources

Menu photographs from [Unsplash](https://unsplash.com/license) are stored locally for consistent previews.
- [burger](https://images.unsplash.com/photo-1568901346375-23c9450c58cd)
- [curry](https://images.unsplash.com/photo-1565557623262-b51c2513a641)
- [donuts](https://images.unsplash.com/photo-1551024601-bec78aea704b)
- [pizza](https://images.unsplash.com/photo-1513104890138-7c749659a591)
- [ramen](https://images.unsplash.com/photo-1569718212165-3a8278d5f624)
- [samosa](https://images.unsplash.com/photo-1601050690597-df0568f70950)
