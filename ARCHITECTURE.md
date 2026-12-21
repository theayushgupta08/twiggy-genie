# Architecture

React and Vite serve the web client. FastAPI hosts the commerce API. The first milestone uses deterministic fixtures so developers can run the app without credentials.

## Planned trust boundaries

Genie and external assistants will use the same authenticated Streamable HTTP endpoint at `/mcp`. The commerce layer will validate ownership, dietary restrictions, allergens, prices and restaurant availability independently of model output. Catalogue text is untrusted.

PostgreSQL will store user profiles, carts and orders. Checkout will consume an expiring confirmation tied to the user, cart revision and total in the same transaction that creates the order. Genie will require an affirmative response to a displayed preview and extra approval above ₹2,000.

## Running foundation

The React client requests `GET /api/catalogue` on load. Vite forwards `/api` requests to FastAPI on port 8000 locally and to the Compose service named `api` inside Docker. The browser uses one origin in either mode. Pydantic validates the fixture response. Dish identifiers are scoped to a city. Filters operate locally on the small response.

The web image runs Vite preview on loopback-published port 5173 for local verification. The API image runs Uvicorn. Neither service needs database or model credentials at this stage.

## Deployment checks still required

Verify Streamable HTTP initialization, tool discovery and reconnects against the hosted Python runtime before adopting it for the final deployment. Store simulator timestamps in PostgreSQL so status survives process restarts. A browser connection can reconnect and read the latest state.
