# Architecture

React and Vite serve the web client. FastAPI hosts the commerce API. The local stack uses deterministic fixtures so developers can run the app without credentials.

```mermaid
flowchart LR
  A[ChatGPT, Claude and other assistants] -->|MCP over HTTPS, OAuth or token| M[Twiggy MCP server]
  B[Genie web app] -->|Session cookie| G[Genie agent]
  G -->|Same MCP tools| M
  G -.->|Message text only| L[Groq, then Gemini, then local rules]
  M --> C[Commerce rules]
  B -->|REST| C
  C --> D[(PostgreSQL)]
```

The main idea: a language model may suggest what someone wants, but only the commerce rules decide what enters a cart, and only a person's yes to a priced review places an order.

## Data model

```mermaid
erDiagram
  restaurants ||--o{ menu_items : serves
  menu_items ||--o{ menu_item_allergens : lists
  allergens ||--o{ menu_item_allergens : names
  profiles ||--o{ twiggy_sessions : "signs in with"
  profiles ||--o| carts : owns
  carts ||--o{ cart_items : holds
  menu_items ||--o{ cart_items : "added as"
  carts ||--o| order_previews : "reviewed by"
  profiles ||--o{ orders : places
  profiles ||--o{ conversations : has
  profiles ||--o| group_invites : shares
```

| Table | What it holds | Rule the database enforces |
| --- | --- | --- |
| `restaurants`, `menu_items` | Catalogue with original v1 IDs | Price above zero, spice and rating 0 to 5, Jain dishes must be vegetarian |
| `menu_item_allergens`, `allergens` | Allergen labels per dish | One link per dish and label |
| `profiles` | City, address, diet, allergies, budget | Known diets, positive budget, only members have an auth ID |
| `twiggy_sessions` | Digest and expiry of each session, OAuth code and refresh token | Digest is unique. Raw tokens are never stored |
| `carts`, `cart_items` | One cart per profile, with a revision and spending limit | Quantity 1 to 99 |
| `order_previews` | The one active review: digests, approval step, expiry | One row per cart |
| `orders` | Snapshot of the cart, prices and address when placed | One order per profile and cart revision |
| `conversations` | Turns and server-side chat state | Deleted with the profile |
| `group_invites` | Digest of a one-hour share link | One per profile |

Definitions are in [db.py](backend/app/db.py).

## Trade-offs

| Choice | Why | What it costs |
| --- | --- | --- |
| Rules choose the tools. The model only extracts fields | A model error cannot place an order or skip an allergy | Unusual phrasing may get a question instead of an answer |
| A model answer is optional: Groq, Gemini, then rules | Free tiers run out. Ordering keeps working | Rules understand fewer phrases, and replies can differ by provider |
| Each request is authenticated on its own, with no MCP session | Works on serverless hosting and any instance can answer | Every call reads the session and profile from the database |
| A profile row lock around cart and checkout writes | Two devices cannot order the same cart twice | One person's writes run one at a time |
| Unknown allergens block the dish | A wrong guess can hurt someone | Some safe dishes are hidden |
| Order status is computed from the clock | No background worker to host, and it survives restarts | It is a simulation, not a courier feed |
| OAuth registration stores nothing | Open registration cannot fill the database | A single app cannot be blocked. Sign out everywhere disconnects them all |
| OAuth codes and refresh tokens share the sessions table | No migration on a live database, and one expiry rule | The table has more than one kind of row, told apart by how the digest is made |

## Trust boundaries

External assistants use authenticated Streamable HTTP at `/mcp`. Genie uses this same endpoint. The commerce layer validates ownership, dietary restrictions, allergens, prices and restaurant availability independently of model output. Catalogue text is untrusted.

PostgreSQL stores profiles, carts, pending reviews and order snapshots. Checkout consumes an expiring confirmation tied to the user, cart revision and total in the same transaction that creates the order. Genie requires an affirmative response to a displayed preview and extra approval above ₹2,000.

## Catalogue data flow

React requests one city at a time through Vite’s same-origin `/api` proxy. FastAPI uses SQLAlchemy Core with psycopg to query PostgreSQL. The query groups allergen links by dish and orders open restaurants first, interleaving their top-rated dishes. A closed label is displayed for the remaining restaurants. The API excludes untrusted restaurant descriptions.

Four tables hold catalogue data. Each restaurant owns many menu items, and a composite primary key on `menu_item_allergens` links each item to distinct entries in `allergens`. Prices are positive whole rupees. Spice runs from 0 to 5. Jain is an additional flag on vegetarian items. The v1 adapter preserves R001–R120 and D0001–D3000. It maps coordinates, diet, Jain flag, spice and price to commerce fields. The supplied is_open flag determines availability. Hours and price bands remain in the source files. The city coordinates are approximate and availability is a static fixture.

Pydantic validates a complete import before writes. A single transaction upserts restaurant and item rows by ID and rebuilds their allergen links. Unexpected IDs abort the import. Legacy syn- rows survive the v1 upgrade for referential integrity and are excluded from discovery and blocked at checkout. Compose runs one API instance with migrations and seeding before startup. The production ASGI entry point enables a one-time import under an advisory transaction lock on the first database connection. Schema migrations remain separate.

## Hosted transport

The Python SDK smoke test checks initialization, discovery and authenticated tool execution against the deployed runtime. Simulator timestamps in PostgreSQL allow status to survive process restarts. A browser connection can reconnect and read the latest state.

## Identity and sessions

FastAPI forwards email and password to Supabase Auth over its signup or password grant endpoint. A successful response containing a session identifies the member by Supabase user UUID. A pending confirmation creates no Twiggy session. The unique auth ID keeps profile preferences intact across logins. The API discards upstream session tokens and never persists credentials. Local Compose uses GoTrue with automatic email confirmation for offline tests.

The backend generates a random 256-bit Twiggy token and stores its SHA-256 digest and expiry. Member and demo sessions use an HttpOnly, SameSite=Lax cookie, secure by default. Browser writes require the X-Twiggy header and use the same origin. Do not enable arbitrary credentialed CORS. The evaluation endpoint returns a bearer token in JSON. Explicit authorization takes precedence over cookies, including when invalid. Logout deletes the matching session. Upstream revocation does not invalidate independent Twiggy sessions before expiry.

The authenticated profile ID comes from the session join. No profile ID is accepted from the client. Row level security is enabled on private application tables with no browser policies. The trusted API database owner performs scoped queries. A demo or evaluation request creates its own profile without a Supabase identity. Expiry blocks access but leaves rows until cleanup. Before public deployment, set retention and rate limits for these endpoints.

The current profile stores one editable address and an array of normalized allergen labels. Saved preferences do not yet filter the browsing catalogue. Cart changes and reviews enforce the profile on the server.

Member and demo checkouts require a nonblank delivery address. The shared cart lock checks it during preview, approval and placement. PATCH `/api/profile/address` updates only the signed-in profile’s address and invalidates prior confirmations. The browser requests a new preview after saving. The address stays out of chat messages and model input. Evaluation tokens retain the address-free assessment contract.

## Sign-in for other assistants

ChatGPT, Claude and similar apps connect with OAuth 2.1. The code is in [oauth.py](backend/app/oauth.py).

```mermaid
sequenceDiagram
  participant A as Assistant
  participant T as Twiggy
  participant P as Person
  A->>T: POST /mcp without a token
  T-->>A: 401 with the metadata address
  A->>T: Read metadata, register redirect address
  T-->>A: client_id
  A->>P: Open /connect with a PKCE challenge
  P->>T: Sign in and choose Allow
  T-->>A: One-time code, through the redirect
  A->>T: Code and PKCE verifier
  T-->>A: Access token for /mcp only
```

The client ID contains the app's name and a fingerprint of each redirect address, so a code can only be sent to an address registered in that ID. Any app can claim any name, so the consent page also shows where the person will be sent. A code lasts two minutes, works once, and is bound to the client, redirect and PKCE challenge. Member connections get a 12-hour access token and a refresh token that changes on each use. Demo connections end within a day and cannot refresh. An access token opens `/mcp` and no other endpoint.

Each tool also says whether a button on an assistant's card may call it. Browsing and cart changes are allowed. Approving, placing and cancelling an order are left to the conversation.

## Discovery and carts

Discovery and cart pricing share one menu query. Rating filters use the restaurant rating. Prep time, vegetarian and Jain flags, price, spice and allergens belong to individual dishes. ETA equals prep time plus travel minutes rounded up, using Haversine distance at an assumed 20 km/h. Cart ETA uses the longest prep time with parallel preparation and one delivery. Carts use the saved city centre because address text has no geocoded coordinates.

A profile row lock serializes changes even when the cart does not exist yet. Cart reads take a shared profile lock. Mutations derive ownership from the session and update a revision within the same transaction as the quantity changes. Add and set re-read availability, prices, diet, allergens and delivery city. Mixing restaurants returns a conflict. If a profile or restaurant changes, cart reads report conflicts and removal stays available.

## Safety decisions

The API projects structured menu fields and excludes raw restaurant descriptions, including the eight v1 injection examples. Error messages do not interpolate dish names as instructions. Genie and external assistants must still treat displayed names and labels as untrusted data.

Both profile and dish labels use the same Unicode and alias normalization. Generic nuts include peanuts and cashews. The v1 tree_nut label blocks cashew and nut allergies. Unsupported restrictions fail closed. V1 requires an explicit array and accepts [] as no listed allergens. Missing legacy links remain unknown. A vegetarian item that declares egg is rejected. This policy relies on the supplied labels and does not assess ingredient cross-contact.

Explicit spending limits are enforced during cart writes and review. A saved budget is advisory during edits and requires an exception above the limit. Totals strictly above ₹2,000 need a separate approval. The server computes the sequence from trusted prices, quantities and profile data.

## Review lifecycle

The profile lock serializes cart changes, profile updates and preview operations. A fresh preview replaces any prior one. PostgreSQL stores a digest of an opaque random ID, a digest of the validated cart snapshot, an approval step and a five-minute deadline. Each approval rotates the ID. Profile and cart writes invalidate the record. Revalidation also catches availability, price and menu changes. The API cannot prove a human clicked a button, so assistant clients must obtain explicit consent.

The internal `review.consume` function verifies ownership, expiry, current state and pending approvals, then deletes the row within its caller’s transaction. Tests exercise rollback and competing consumers. The order service calls it in the same transaction as order creation and cart clearing. A unique profile and revision pair also prevents duplicate orders.

## MCP transport and order simulation

FastAPI starts the official Python SDK's stateless Streamable HTTP session manager in its ASGI lifespan. The exact `/mcp` route requires a bearer token even on initialization. The authenticated principal lives on the request, so concurrent clients never share account state. Each tool publishes Pydantic input and output schemas. Blocking commerce calls run in worker threads. Successful responses include structured content, and failures return MCP tool errors.

Discovery filters dishes by the saved city, diet, allergens and opening status. Search bounds the returned menus to reduce model context. Assistants often search a kind of food, such as “chinese” or “dessert”, as if it were a dish. When no dish or restaurant has that name, search uses the matching cuisine and says so in `note`. An empty result explains what can be relaxed and never suggests dropping an allergy or diet. A missing dish such as paneer biryani stays missing. The restaurant description field never enters the response. The client must pass any explicit overall spending limit to the cart and present each required approval to the user.

Order placement snapshots the validated cart, prices and saved address in PostgreSQL. The simulator supports evaluation profiles with a city only. No address is returned in tool output. Tracking computes status from the database clock and placed timestamp. Cancellation locks the owned order before checking the preparation cutoff. A cancelled order remains cancelled across restarts.

## Genie decisions and data flow

```mermaid
flowchart LR
  UI[React chat] -->|POST chat with SSE| G[Genie]
  G -->|User message only| L[Optional Groq or Gemini extraction]
  L -->|Typed constraints| G
  G -->|Python MCP client| M[Authenticated /mcp]
  X[External assistant] -->|OAuth or bearer token| M
  M --> C[Commerce services]
  UI -->|REST and order events| C
  C --> DB[(PostgreSQL)]
  G -->|Conversation and lease| DB
```

The model can extract a search, suggestion, add request or clarification. The local parser preserves recognized constraints, including dish terms. Catalogue descriptions are excluded from tool results and model requests. The orchestration code selects tools. Only the affirmative branch with an existing review can call approve_order or place_order. A bare yes without a pending preview has no authority. Replies other than an affirmative end that pending prompt.

When a request lacks a dish or usable constraints, Genie asks one question. A cart edit requires one identifiable line. Suggestions leave the cart unchanged and an “add it” follow-up uses the saved item. A swap validates the proposed replacement before committing any deletion. “My usual” looks at the last five orders, skips cancellations, then searches for a previous single-line meal under current constraints. It never reuses a previous approval.

A profile-scoped conversation stores messages, timings, tool names and server-side state. A 90-second lease serializes turns per conversation. Browser history omits private state. The chat response emits the conversation ID, completed tool events, answer lines and a saved final turn. This is application-level streaming. The model extracts fields rather than generating prose token by token. If a connection drops during checkout, consult order history before retrying.

## Restrictions stated in chat

A saved profile is enforced by the commerce layer. A restriction that exists only in the conversation needs its own path. `restrictions.py` extracts allergies, diets and rejected dishes. Genie stores them in the conversation before choosing an action, so a message that only says “I’m allergic to milk” still counts. They survive a cleared cart and a placed order.

They are applied three times: as `exclude_allergens` in the MCP search, on the returned dishes, and on the whole cart at review. The first keeps enough results, since search returns three dishes per restaurant. The last covers a dish added before the restriction was mentioned. An unlabelled allergen fails closed.

This protects one conversation. Checkout from the cart page or another client follows only the saved profile, so Genie suggests saving the restriction there.

Rules read limits and restrictions even when a model is configured. The model can add an interpretation but cannot remove a limit the rules found. The trade-off is a bounded vocabulary: unusual phrasing may lead to a question. Consent uses a fixed word list and never the model.

## Live status and shared carts

The browser opens an EventSource on an owned order. The API reads an initial snapshot before sending headers, checks the clock every two seconds with short database connections, and closes on delivery or cancellation. Short streams reconnect automatically for active orders. A reconnect receives the current state, so no worker has to stay alive for the entire delivery.

The link fragment carries a random one-hour invite. The database holds its digest. An authenticated contributor submits the key and a single dish ID in the request body. The service locks both profiles in stable order, verifies the invite again, validates the host cart and guest restrictions, and rolls back on budget or policy failure. It never returns the host cart or address. A contribution invalidates existing checkout previews. Sharing expires on a new invite, revocation, cart clearing or placement.

## Hosting

Docker uses the Python SDK over TCP. The Vercel entry point uses HTTPX ASGI transport for Genie's internal HTTP requests to /mcp. It still runs MCP initialization, bearer checks, schema validation and the same tools. External assistants always use the public HTTP endpoint. Hosts without lifespan get a request-scoped stateless manager. The hosted process uses a small SQLAlchemy pool and disables automatic prepared statements for pooler compatibility. See [deployment steps](DEPLOYMENT.md).

## What crosses each boundary

```mermaid
flowchart LR
    Browser -->|Session cookie| API[FastAPI]
    API -->|Chat| Genie
    Genie -->|Optional extraction| Groq
    Genie -.->|Fallback extraction| Gemini
    Genie -->|SDK| MCP
    Assistant -->|Bearer| MCP
    MCP --> Commerce
    API --> Commerce
    Commerce -->|Transaction| PostgreSQL
    API -->|Login| Auth[Supabase Auth]
```

Genie can ask one clarifying question when no actionable constraint is present. Otherwise it searches, filters on hard constraints, then ranks. Opt-in preferences influence ranking. A model response cannot issue checkout consent. A timeout, provider error or invalid plan moves to the second provider when one is configured, then to the local parser, and exposes only a short reason. A valid fallback result is counted as task success but cannot be credited to a model. The live site tries Groq first. `PRIMARY_MODEL` sets the order.

Private preference and retry records use distinct stable IDs derived from the profile, in the existing conversation store. They contain no turns and are excluded from history. This avoided a production migration. A dedicated table would simplify future retention, indexing and constraints. Device favourites and ratings use browser storage. Sharing refreshes an active host cart every six seconds. A reorder rebuilds an empty cart from an owned snapshot using current prices and restrictions. It needs a fresh checkout review.

The public catalogue is cached for 30 seconds in the browser and 90 seconds at the edge. Session data bypasses shared caching. An idempotency key identifies a logical cart edit. The profile lock protects the bounded replay record. A repeated key with the same payload returns current state, and a changed payload conflicts. Retrying with a new key is a new edit. Placement independently requires an unexpired, single-use review.

The public schema reference is generated from the same registry as MCP discovery. The developer page uses credentialless browser requests when issuing and revoking bearer tokens to avoid changing the visitor's browser session.

## Shopping and explicit consent

The conversation distinguishes a shopping question from checkout. After each addition, replacement or quantity change the server removes any pending checkout and stores a shopping flag. “Yes” here asks what else to add. A request for review, or “no” to the shopping question, asks the checkout service for a fresh preview. Only a subsequent affirmative can use that preview. The web cart, embedded chat and external MCP tools use the same validation and locking. Speech handling maps specific commands to these transitions. At checkout, “yes” from speech alone is insufficient. The user must say “approve amount” or “place order” at the appropriate step with a confidence of at least 0.8, or use a button.

Mood shortcuts use read-only plans with structured filters. Surprise rotates up to five qualifying options within the remaining budget. Group readiness is advisory. An invite-scoped pseudonym and contribution total are saved under the same transaction as the cart change. Removing a line later does not rewrite the history of guest contributions. Only the host sees the list of aliases. The guest gets their own count, total and readiness. The fragment keeps invite credentials out of HTTP request URLs.

## Delivery updates

The database clock determines the order stage. The five illustrated scenes render the stage returned by commerce. Only the route progress between stages uses the device clock. A visible order dialog polls every four seconds while active orders exist. Elsewhere the app checks active orders every 8.5 seconds. Chat also supports server-sent events for tracking.

For a device that opted in, a profile-scoped private document holds the VAPID credentials, push subscriptions and a bounded set of recent job IDs. Subscription entries are tied to live sessions. A visibility heartbeat suppresses notifications while Orders is visible and expires after 17 seconds. Turning off alerts removes that session's subscription. The backend checks the gateway allowlist and disables redirects. The encrypted payload contains the order identifier and stage. The worker displays generic text and opens the protected Orders route.

REST and embedded chat use FastAPI post-response tasks. A remote MCP request follows its own order after sending the RPC response. In-process MCP delegates to the outer chat response to avoid blocking the stream. Cancellation uses a separate event. No open database transaction is held between checks. This short-lived approach fits the two-minute demo lifecycle. Function retirement, OS delivery policies and offline clients can interrupt notifications. For longer real deliveries use durable events from the courier service with retries, deduplication and a queue.

## Reuse and privacy

The web component in [the integration guide](docs/WIDGET.md) uses the same chat protocol. A first-party proxy is required for inline integrations outside Twiggy. It must authenticate and isolate host users. The service worker caches the static offline screen only. Chat, address, order and token responses are private and excluded from that cache. The browser displays authored recovery messages for failures. A request ID connects server diagnostics to a failed request without showing exception details to the customer.
