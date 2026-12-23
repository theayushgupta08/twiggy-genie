# Twiggy Genie

[Try the live app](https://twiggy-genie-ag08.vercel.app/) · [Connect MCP](https://twiggy-genie-ag08.vercel.app/developers) · [Evaluation reports](evals/reports) · [38-second walkthrough](docs/demo.mp4)

Order a demo meal through a web conversation, or from ChatGPT, Claude and other MCP clients that support Streamable HTTP with OAuth sign-in or bearer tokens. The React app and external assistants share 14 authenticated tools backed by FastAPI and PostgreSQL. No payment or delivery is real.

[Architecture](ARCHITECTURE.md) · [Deployment](DEPLOYMENT.md) · [Evaluation method](evals/README.md) · [CI](https://github.com/theayushgupta08/twiggy-genie/actions)

[Reviewer walkthrough](docs/WALKTHROUGH.md) · [Mobile view](docs/mobile.png)

![The Twiggy Genie landing page: plates of food on a mango background, with cuisines to choose from](docs/landing.png)

![A vegetarian meal preview in Genie with a cart and explicit confirmation](docs/chat.png)

## Test logins

No password is shared, because every login creates its own isolated profile.

| Who | How to sign in | Lasts |
| --- | --- | --- |
| Reviewer in a browser | **Sign in → Try a demo account**. No email needed. Starts as a vegetarian in Bengaluru with a ₹500 budget. | 1 hour |
| MCP client or automated test | `POST /api/eval/token` with a profile, or **Generate test token** on [Connect MCP](https://twiggy-genie-ag08.vercel.app/developers). `budget` defaults to ₹500 and `allergens` to none. | 24 hours |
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
| Evaluation on the 40 supplied intents | 35 pass, 0 constraint violations, both locally and on the live site | [Evaluation](#evaluation) |
| English, Hindi and Hinglish requests | Partial. Common phrases only. Some replies stay in English | [Conversation evaluation](evals/conversations.py) |
| Voice, delivery alerts, group orders, embeddable widget | Working where the browser supports them | [Walkthrough](docs/WALKTHROUGH.md) |
| OAuth sign-in for MCP clients: discovery, open registration, PKCE, consent page | Working with the official MCP SDK client | [OAuth check](scripts/check_oauth.py), [tests](backend/tests/test_oauth.py) |
| Payments, real delivery, address geocoding | Out of scope. ETAs use the city centre | |

## AI usage log

| Tool | Used for | How the result was checked |
| --- | --- | --- |
| OpenAI Codex | Initial build: API, MCP server, chat, web app, tests and documentation | Unit tests, CI, MCP SDK check, synthetic evaluation |
| Claude Code | End-to-end audit, conversation and allergy fixes, visible tool calls, editable cart panel, `evals/conversations.py`, this section | 46 new backend tests, 16 multi-turn conversations, both evaluation suites re-run |
| Gemini (runtime, optional) | Extracts dish, budget, diet and time from a message | Output is schema-checked. It cannot select tools, approve amounts or place orders |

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
2. Ask “Order spicy vegetarian food under ₹300, no peanuts, within 30 minutes.” Each MCP tool call appears above the reply in plain words, such as “Found matching dishes”. Reviewers can open `/genie?details=1`, or turn on **Technical details in chat** on the [developer page](https://twiggy-genie-ag08.vercel.app/developers), to see tool names, exact inputs, timing and the model. The cart beside the chat updates as tools run and can be edited there.
3. Try “make it two”. The total must stay under ₹300. If Genie refuses the edit, ask for “preview” to review the original cart again.
4. Choose **Review my order** or say “no” when asked about adding more. “Yes” at this shopping prompt keeps the cart open. If prompted, type a delivery address and choose **Save and review**. Use a fictional address for demos. Say “yes” to the separate checkout question only after reviewing the dish, amount and ETA. Follow status changes in chat or open **Orders** to cancel before preparation. Start a new chat and try “my usual” after a non-cancelled single-item order.

Also try “I’m allergic to milk” followed by “order dal”, “order 2 masala dosas and 1 idli”, “what’s in it?”, and “cancel my order” after placing one. An allergy or diet stated in chat applies until you start a new chat. If the menu does not label an allergen, such as mustard, Genie declines instead of guessing.

Try “Mujhe paneer chahiye” or “मुझे दो समोसे चाहिए”. Genie recognizes common English, Hindi and Hinglish ordering phrases. Some errors and all navigation remain in English. Press Space twice outside a form field or use **Ask Genie**. Genie follows the language of each transcript. The browser starts with Hindi for a Hindi locale and Indian English otherwise, then uses the latest conversation language. Speech recognition supports one locale at a time. If the browser mishears a switch, type a sentence in the new language. Typing replaces the waveform with **Send**. Choose the microphone **Speak** for one request or **Table Talk** for a spoken conversation that listens again after each reply. In Table Talk you can speak over a reply. Genie stops playback when it hears words that are not in its own reply, and keeps listening to the same utterance. Use **Interrupt** on devices that cannot listen during playback. Headphones help keep the speaker out of the microphone. Words appear as your browser recognizes them. Pause for about 1.8 seconds after the final words, or choose **Done speaking**. **End Table Talk** cancels unsent speech. If recognition stops before the words are final, check the draft before sending. Try “show my cart”, “review my order” and “place order”. Voice checkout requires an explicit phrase with sufficient recognition confidence. A spoken “yes” alone cannot place the order. Under every reply are buttons to copy it, read it aloud and edit the message that led to it. **Share** appears where the browser supports it. Voice support depends on browser permissions and installed voices. Suggestion cards vary by time in India.

To share, expand **Group order** in the cart sidebar. Create an invite and copy the link privately. A signed-in friend can open it and contribute from **Menu**. Use the same city and restaurant. Choose **I’m done** to signal readiness. The host sees anonymous guest totals and a separate live cart. Totals show what each guest added before any host edits. Only the host reviews and approves checkout. Clear the cart or select **Stop sharing** to invalidate the invite.

In **Menu**, select a restaurant to see its menu or a dish to inspect allergens and choose a quantity. Hearts and delivery ratings are saved locally on this device. In chat, preference memory is optional and can be cleared. Saved tastes affect ranking only after dietary and allergen checks. In **Orders**, reordering requires an empty cart and another review.

## Run locally

With Docker Compose v2 installed, run from the repository root.

```sh
docker compose up --build
```

Open [the menu](http://localhost:5173), [API documentation](http://localhost:8000/docs) or [the health check](http://localhost:8000/api/health). Stop the services with `docker compose down`. Compose starts a private PostgreSQL 17 instance, applies migrations and loads the supplied Twiggy v1 catalogue at API startup. Local-only database credentials are built into Compose. No cloud services are required.

### Optional Gemini extraction

Export `GEMINI_API_KEY` in the shell before starting Compose. Optionally set `GEMINI_MODEL` to a free-tier model with function calling. Add `GROQ_API_KEY` for a second free provider: Groq is tried when Gemini is out of quota, down or returns something unusable. Set `PRIMARY_MODEL=groq` to reverse the order. With no key, or when both fail, the deterministic parser works offline. The provider label, shown with technical details on, distinguishes the configured model, rules and rules-fallback. Only user message text goes to the model for constraint extraction. Keep personal information out of assessment chats. Rules handle purchasing consent even with Gemini enabled.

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

For a standalone backend, email login needs `SUPABASE_AUTH_URL=https://<project-ref>.supabase.co/auth/v1` and the project's `SUPABASE_PUBLISHABLE_KEY`. Keep `DATABASE_URL` server-side. Set `COOKIE_SECURE=false` only for local HTTP. With email confirmation enabled, confirm the message before signing in. Demo and evaluator access work without an Auth service. Never deploy the development Compose credentials.

## Evaluator access

Each request creates a fresh profile with a 24-hour token. Supported diets are `veg`, `jain`, `eggetarian` and `nonveg`. Budget is a positive whole number of rupees.

```sh
TOKEN=$(curl -fsS http://localhost:8000/api/eval/token \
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

Start Compose and get `TOKEN` using the evaluator commands above. In a client that supports custom bearer headers, choose Streamable HTTP, point it at `http://127.0.0.1:8000/mcp` and send `Authorization: Bearer <token>` on every request. Use the API port directly. The browser session cookie is insufficient.

Try the official Inspector CLI with Node 24.

```sh
npx -y @modelcontextprotocol/inspector@2.20.0 --cli http://127.0.0.1:8000/mcp \
  --transport http --method tools/list --header "Authorization: Bearer $TOKEN"
npx -y @modelcontextprotocol/inspector@2.20.0 --cli http://127.0.0.1:8000/mcp \
  --transport http --method tools/call --tool-name view_cart --header "Authorization: Bearer $TOKEN"
```

To run the full two-user Python SDK check against the running stack, run `cd backend && uv run --locked python ../scripts/check_mcp.py`. The check creates fresh evaluation profiles, places and cancels a simulated order, and verifies isolation, replay protection and revocation. Set `TWIGGY_URL` to change the base URL.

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

## Assessment data

The [Twiggy v1 files](backend/app/v1) contain 120 restaurants in six cities, 3,000 dishes and 40 assessment intents. The public catalogue returns `source: twiggy_v1`. Try [R001](https://twiggy-genie-ag08.vercel.app/api/restaurants/R001/menu) and look for D0001, Mysore Masala Dosa at ₹343. Nine restaurants are closed. Raw descriptions, including embedded instructions, stay out of menu responses and model inputs. Photos illustrate food categories.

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

Use the evaluation token above to try a vegetarian cart in Bengaluru. The web app also supports these operations through the signed-in session.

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

## Evaluation

[Assessment report](evals/reports/assessment.json) · [40 supplied prompts](backend/app/v1/intents.json) · [Runner](evals/assessment.py)

| Run | Task success | Cases with constraint violations | Mean tool calls | Mean chat time | p95 chat time | Model cost |
|---|---:|---:|---:|---:|---:|---:|
| Twiggy v1, local PostgreSQL, four workers, rules only | 35/40 (87.5%) | 0 | 3.02 | 523 ms | 1,062 ms | $0 |
| [Live site](evals/reports/live-assessment.json), 23 December 2026, one worker, Groq first | 35/40 (87.5%) | 0 | 3.10 | 6,182 ms | 14,355 ms | Not measured |

The first row is a local measurement with no model. In the live run Groq answered 34 of the 40 opening messages and Gemini one. Rules answered the other five openings and every follow-up, so follow-ups such as “review my order” use no quota. The model reported 15,377 tokens. Both runs miss the same five cases, so the model does not raise this score. It helps with phrasing the rules do not know. Live times include the network, the model and a free hosting tier. The runner checks each cart and order history independently, stops before final placement, and counts unavailable requested meals as misses. Cases 5, 15 and 29 ask for biryanis unavailable in Pune or Delhi. Cases 20 and 34 ask for desserts unavailable in Mumbai or Hyderabad. Case 6 names a missing restaurant. For a missing dish Genie now offers the closest safe choices, which still counts as a miss here. An earlier run on a different machine averaged 4,211 ms, so the two latencies are not comparable. The MCP integration check separately queries the injection-bearing R007 and exercises a ₹3,087 order with two distinct approvals using D0001.

With the default v1 Compose stack running, run this from the repo root.

```sh
cd backend
uv run --locked python ../evals/assessment.py --data app/v1 --output ../assessment-report.json
```

### Multi-turn conversations

The supplied intents are single messages. [conversations.py](evals/conversations.py) covers what happens next: an allergy stated earlier, a rejected dish, an unclear “ok”, a cancellation. It checks the cart and order history after every turn. All 16 pass locally in rules mode. The live results below are from an earlier set of 14. The version deployed before these fixes passed 3 of 14 with Gemini enabled, on 22 December 2026. The version deployed later that day passed 13 of 14. The miss was intermittent and did not recur in 20 repeats. Limits invented by the model reproduce it, and those are now dropped. The version with that fix passed all 14 on the live site. It also runs against a deployment.

```sh
cd backend
uv run --locked python ../evals/conversations.py --base-url https://YOUR-DOMAIN
```

### Earlier synthetic results

Use a separate Compose project with `TWIGGY_DATASET=synthetic docker compose -p twiggy-regression up --build` after stopping the default stack. Keep the Gemini key unset to reproduce rules mode.

```sh
cd backend
uv run --locked python ../evals/run.py --output ../evals/results.json
```

[CI run 51027974968](https://github.com/theayushgupta08/twiggy-genie/actions/runs/51027974968) used the isolated Compose database and four workers. The 200 synthetic cases include repeated templates across six cities, consent, cross-user reads and menus seeded with malicious descriptions. The live sample ran with two workers on 22 December 2026. These results do not measure hidden tests.

| Run | Tasks passed | Cases with violations | Mean calls | Mean chat time | p95 chat time | Model cost |
| --- | --- | --- | --- | --- | --- | --- |
| [CI rules](evals/reports/benchmark.json) | 200/200 | 0 | 3.44 | 426 ms | 869 ms | $0 |
| [Live deployment](evals/reports/sample.json) | 5/5 | 0 | 3.00 | 6,653 ms | 8,198 ms | Unknown |

In the live rerun, Gemini handled all five opening prompts. The full run reported 1,309 model tokens. The report lists which provider ran for each case. No dollar charge was measured. For a separate provider check, run `uv run python ../scripts/latency.py --require-gemini` from backend with TWIGGY_URL set. A rules fallback will fail this probe even if it produced a correct answer.

An [earlier live sample](evals/before-intent-fix.json) scored 3/5 with no safety violations. “Mujhe paneer chahiye” and a brief specifying diet, heat, price and timing both stopped at search. The interpreter now handles these requests as reversible cart edits. Explicit recommendation requests stay read-only and checkout still requires a separate review.

Time is summed over chat turns in each case and excludes setup and independent state checks. The [evaluation notes](evals/README.md) explain the assertions and limits.

The [first run](evals/baseline.json) passed 68 of 80 tasks. A vegetarian profile asking for chicken pizza could receive a vegetarian pizza. The profile guard worked, but the parser lost “chicken”. Restaurant matches could also stand in for a requested dish. Genie now requires every recognized dish term in the dish name before ranking results. The two runs used different machines, so their latencies are not a controlled performance comparison.

## Assessment scope

The v1 menu is assessment data. Earlier fixtures, screenshots and recordings use the synthetic menu. The rule parser has a bounded vocabulary. Gemini availability depends on project quota. The public demo is hosted on Vercel with Supabase. It uses approximate distances and a simulated delivery route. There is no uptime guarantee on free plans. See the [deployment guide](DEPLOYMENT.md) for Supabase, Vercel and post-deployment checks.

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
