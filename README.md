# Twiggy Genie

A food ordering project for MCP clients and a multilingual web assistant.

**Phase 1** includes a read-only restaurant menu. Switch cities, search by restaurant or dish, and combine vegetarian and under-₹300 filters. Each card lists the price, declared allergens and preparation time. Delivery estimates and checkout are still in development.

## Run locally

With Docker Compose v2 installed, run from the repository root.

```sh
docker compose up --build
```

Open [the menu](http://localhost:5173), [API documentation](http://localhost:8000/docs) or [the health check](http://localhost:8000/api/health). Stop the services with `docker compose down`. No credentials are required.

### Development without Docker

Install Python 3.12, [uv](https://docs.astral.sh/uv/), and Node.js 24. Use two terminals from the repository root.

```sh
cd backend
uv sync --locked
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

## Data and evaluation

`GET /api/catalogue` returns six synthetic recipes repeated across six illustrative cities with different prices. The photos are illustrative. These fixtures are unsuitable for real allergy decisions. The official catalogue and 40 assessment intents have not been supplied. No assessment results are claimed.

The [architecture](ARCHITECTURE.md) describes the planned authenticated MCP and confirmation flows. The evaluation token route, MCP tools, Gemini chat and live deployment are pending.

## Image sources

Menu photographs from [Unsplash](https://unsplash.com/license) are stored locally for consistent previews.
- [burger](https://images.unsplash.com/photo-1568901346375-23c9450c58cd)
- [curry](https://images.unsplash.com/photo-1565557623262-b51c2513a641)
- [donuts](https://images.unsplash.com/photo-1551024601-bec78aea704b)
- [pizza](https://images.unsplash.com/photo-1513104890138-7c749659a591)
- [ramen](https://images.unsplash.com/photo-1569718212165-3a8278d5f624)
- [samosa](https://images.unsplash.com/photo-1601050690597-df0568f70950)
