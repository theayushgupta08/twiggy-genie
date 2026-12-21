# Architecture

React and Vite serve the web client. FastAPI hosts the commerce API. The first milestone uses deterministic fixtures so developers can run the app without credentials.

## Planned trust boundaries

Genie and external assistants will use the same authenticated Streamable HTTP endpoint at `/mcp`. The commerce layer will validate ownership, dietary restrictions, allergens, prices and restaurant availability independently of model output. Catalogue text is untrusted.

PostgreSQL will store user profiles, carts and orders. Checkout will consume an expiring confirmation tied to the user, cart revision and total in the same transaction that creates the order. Genie will require an affirmative response to a displayed preview and extra approval above ₹2,000.

## Catalogue data flow

React requests one city at a time through Vite’s same-origin `/api` proxy. FastAPI uses SQLAlchemy Core with psycopg to query PostgreSQL. The query groups allergen links by dish and orders open restaurants first, interleaving their top-rated dishes. A closed label is displayed for the remaining restaurants. The API excludes untrusted restaurant descriptions.

Alembic maintains four tables. Each restaurant owns many menu items, and a composite primary key on `menu_item_allergens` links each item to distinct entries in `allergens`. Prices are positive whole rupees. Spice runs from 0 to 5. Jain is an additional flag on vegetarian items. The generator uses deterministic IDs and per-restaurant seeds. The city coordinates are approximate and availability is a static fixture.

Pydantic validates a complete import before writes. A single transaction upserts restaurant and item rows by ID and rebuilds their allergen links. Unexpected existing IDs abort the import. Use this only on a dedicated development database because matching records are refreshed on each run. Compose runs one API instance with migrations and seeding before startup. Hosted deployments should separate migration and import from worker startup.

## Deployment checks still required

Verify Streamable HTTP initialization, tool discovery and reconnects against the hosted Python runtime before adopting it for the final deployment. Store simulator timestamps in PostgreSQL so status survives process restarts. A browser connection can reconnect and read the latest state.

## Identity and sessions

FastAPI forwards email and password to Supabase Auth over its signup or password grant endpoint. A successful response containing a session identifies the member by Supabase user UUID. A pending confirmation creates no Twiggy session. The unique auth ID keeps profile preferences intact across logins. The API discards upstream session tokens and never persists credentials. Local Compose uses GoTrue with automatic email confirmation for offline tests.

The backend generates a random 256-bit Twiggy token and stores its SHA-256 digest and expiry. Member and demo sessions use an HttpOnly, SameSite=Lax cookie, secure by default. Browser writes require the X-Twiggy header and use the same origin. Do not enable arbitrary credentialed CORS. The evaluation endpoint returns a bearer token in JSON. Explicit authorization takes precedence over cookies, including when invalid. Logout deletes the matching session. Upstream revocation does not invalidate independent Twiggy sessions before expiry.

The authenticated profile ID comes from the session join. No profile ID is accepted from the client. Row level security is enabled on both private tables with no browser policies. The trusted API database owner performs scoped queries. A demo or evaluation request creates its own profile without a Supabase identity. Expiry blocks access but leaves rows until cleanup. Before public deployment, set retention and rate limits for these endpoints.

The current profile stores one editable address and an array of normalized allergen labels. Saved preferences do not yet filter the browsing catalogue. Cart and checkout enforcement belong to later phases.

## Discovery and carts

Discovery and cart pricing share one menu query. Rating filters use the restaurant rating. Prep time, vegetarian and Jain flags, price, spice and allergens belong to individual dishes. ETA equals prep time plus travel minutes rounded up, using Haversine distance at an assumed 20 km/h. Cart ETA uses the longest prep time with parallel preparation and one delivery. Carts use the saved city centre because address text has no geocoded coordinates.

A profile row lock serializes changes even when the cart does not exist yet. Cart reads take a shared profile lock. Mutations derive ownership from the session and update a revision within the same transaction as the quantity changes. Add and set re-read availability, prices, diet, allergens and delivery city. Mixing restaurants returns a conflict. If a profile or restaurant changes, cart reads report conflicts and removal stays available.

The profile budget is advisory during cart editing. Future checkout must revalidate the cart and obtain approval for excess spend. The current allergen comparison uses fixture labels and selected aliases. It does not certify real-world ingredient safety.
