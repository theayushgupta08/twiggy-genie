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
