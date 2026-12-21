# Twiggy Genie

A food ordering project for MCP clients and a multilingual web assistant.

**Phase 5** adds dietary and allergy checks, cart spending limits and checkout reviews. The catalogue serves 3,000 synthetic menu items from 120 fictional restaurants in PostgreSQL. Switch cities, search by restaurant or dish, and combine vegetarian and under-₹300 filters. Each card lists the price, declared allergens, restaurant rating and estimated arrival time. Order placement is still in development.

## Run locally

With Docker Compose v2 installed, run from the repository root.

```sh
docker compose up --build
```

Open [the menu](http://localhost:5173), [API documentation](http://localhost:8000/docs) or [the health check](http://localhost:8000/api/health). Stop the services with `docker compose down`. Compose starts a private PostgreSQL 17 instance, applies migrations and refreshes the synthetic catalogue at API startup. Local-only database credentials are built into Compose. No cloud services are required.

### Development without Docker

Install Python 3.12, [uv](https://docs.astral.sh/uv/), and Node.js 24. Create a dedicated empty PostgreSQL database for synthetic fixtures. Set `DATABASE_URL` in the backend shell to its SQLAlchemy URL (`postgresql+psycopg://USER:PASSWORD@HOST:5432/DATABASE`). Use two terminals from the repository root.

```sh
cd backend
uv sync --locked
uv run alembic upgrade head
uv run python -m app.seed --input ../data/synthetic
uv run python -m pytest -q
uv run uvicorn app.main:app --reload
```

```sh
cd frontend
npm ci
npm test
npm run build
npm run dev
```

## Accounts

Open **Sign in** to create an account, sign in or try a fresh one-hour demo. **Profile** edits delivery city, address, diet, allergens and budget. Browsing stays public. Member sessions last 12 hours.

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

The token endpoint returns `{"token":"..."}`. Verify it with the profile endpoint above until the MCP transport is implemented. Use `PUT /api/profile` for a complete replacement and `POST /api/auth/logout` to revoke the current token.

## Synthetic data

[Restaurants](data/synthetic/restaurants.csv) and [menu items](data/synthetic/dishes.csv) cover Bengaluru, Chennai, Delhi, Hyderabad, Mumbai and Pune. Each city has 20 restaurants and each restaurant offers 25 items. Recipes recur across restaurants with different prices, spice levels, ratings, prep times and allergen lists. Six descriptions contain deliberate prompt injections. The photos and allergen declarations are illustrative.

`GET /api/catalogue?city=Pune` returns one city with 500 items. The default city is Bengaluru. The frontend displays 12 results at a time and searches the entire selected city.

Run from `backend/` with a migrated fixture database.

```sh
# Regenerate the tracked snapshots without accessing PostgreSQL
uv run python -m app.seed --export ../data/synthetic
# Load the same generated data directly
uv run python -m app.seed
# Alternatively import the checked-in snapshots
uv run python -m app.seed --input ../data/synthetic
```

The loader also accepts a JSON file containing `restaurants` and `dishes` arrays with the CSV field names. Use native arrays for allergens in JSON. CSV stores them as JSON strings. The loader validates the synthetic format and counts. An adapter will be needed if the assessment format differs.

## Commerce API

Browse without credentials. All filters apply together to each returned dish. Prices and times use inclusive maximums. The web shortcut “Under ₹300” uses a strict limit of ₹299.

- `GET /api/restaurants?city=Pune&cuisine=North%20Indian&veg=true&max_price=299&min_rating=4&max_eta=30&open_only=true` groups matching dishes by restaurant.
- `GET /api/restaurants/syn-01-01/menu` lists one menu including availability. Add `q`, `jain`, `min_spice` or the same filters except city.
- `GET /api/catalogue` exposes a flat list and available cities. Pass both `latitude` and `longitude` to any discovery endpoint for a custom destination. The default is the city centre.

Use the evaluation token above to try a vegetarian cart in Bengaluru. The web app also supports these operations through the signed-in session.

```sh
CART=http://localhost:8000/api/cart
curl -fsS -H "Authorization: Bearer $TOKEN" "$CART/items" -H 'Content-Type: application/json' -d '{"item_id":"syn-01-01-01","quantity":1}'
curl -fsS -H "Authorization: Bearer $TOKEN" -X PATCH "$CART/items/syn-01-01-01" -H 'Content-Type: application/json' -d '{"quantity":2}'
curl -fsS -H "Authorization: Bearer $TOKEN" "$CART"
curl -fsS -H "Authorization: Bearer $TOKEN" -X DELETE "$CART/items/syn-01-01-01"
curl -fsS -H "Authorization: Bearer $TOKEN" -X DELETE "$CART"
```

POST adds to the quantity. PATCH sets it to an integer from 1 to 99. DELETE removes one line or clears the cart. Each response includes the updated total in whole rupees. The synthetic menu has no extra fees. Exceeding a saved budget produces a warning. No order or payment is created.

## Safety and checkout review

For a local demonstration, sign into a new demo, search for Copper Tandoor and add nine Jain Paneer Kadhai at ₹229 each. Select **Preview order**. The ₹2,061 total exceeds the default ₹500 budget and the ₹2,000 high-value threshold. Approve the budget exception first, then confirm the total separately. The review ends without placing an order.

- A cart add or quantity update can include `max_total_inr`. This inclusive cap applies to the entire cart. Later writes can tighten it. Omitting it or sending a higher number cannot raise it. Removing the last item resets it.
- An authenticated `POST /api/checkout/preview` returns the cart, `confirmation_id`, `expires_at` and `required_approval`. Only one review per profile remains current.
- When an extra approval is required, show the amount and ask the user. Only after consent, send `POST /api/checkout/approve` with `{"confirmation_id":"<current id>","approve":"above_budget"}` or the requested `high_value` step. Each response replaces the ID without extending the five-minute window.
- A null `required_approval` means no extra spending approval is pending. Final order consent and placement are separate, upcoming steps. Treat a 409 as a reason to recheck the cart and obtain a fresh preview.

Run `uv run python -m pytest -q tests/test_safety.py tests/test_review.py` in the configured backend to check the fixture policies and review lifecycle. The fixture labels and alias list cannot establish real-world food safety.

## Evaluation

The official catalogue and 40 assessment intents have not been supplied. No assessment results are claimed.

The [architecture](ARCHITECTURE.md) describes the planned authenticated MCP and confirmation flows. MCP tools, Gemini chat and live deployment are pending.

## Image sources

Menu photographs from [Unsplash](https://unsplash.com/license) are stored locally for consistent previews.
- [burger](https://images.unsplash.com/photo-1568901346375-23c9450c58cd)
- [curry](https://images.unsplash.com/photo-1565557623262-b51c2513a641)
- [donuts](https://images.unsplash.com/photo-1551024601-bec78aea704b)
- [pizza](https://images.unsplash.com/photo-1513104890138-7c749659a591)
- [ramen](https://images.unsplash.com/photo-1569718212165-3a8278d5f624)
- [samosa](https://images.unsplash.com/photo-1601050690597-df0568f70950)
