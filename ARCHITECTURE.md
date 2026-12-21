# Architecture

React and Vite serve the web client. FastAPI hosts the commerce API. The first milestone uses deterministic fixtures so developers can run the app without credentials.

## Planned trust boundaries

Genie and external assistants will use the same authenticated Streamable HTTP endpoint at `/mcp`. The commerce layer will validate ownership, dietary restrictions, allergens, prices and restaurant availability independently of model output. Catalogue text is untrusted.

PostgreSQL will store user profiles, carts and orders. Checkout will consume an expiring confirmation tied to the user, cart revision and total in the same transaction that creates the order. Genie will require an affirmative response to a displayed preview and extra approval above ₹2,000.
