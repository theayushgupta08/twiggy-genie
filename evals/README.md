# Twiggy v1

Run `uv run --locked python ../evals/assessment.py --data app/v1 --output ../assessment-report.json` from backend against the v1 stack. Every supplied case starts with a fresh bearer token. The runner checks cards and cart contents against source records, tests confirmation without giving final consent, and reads back order history. A missing dish counts as a task miss unless refusal or an alternative is expected. Timings sum chat round trips per case. Only rules-only runs report zero model cost. Cases with safety violations fail the command. To score a deployment that uses a free model tier, add `--base-url https://YOUR-DOMAIN --jobs 1 --pause 5`. The summary counts which provider answered each turn, so a rules fallback is never credited to a model.

Published runs are in [reports](reports).

Run `uv run --locked python ../evals/conversations.py` for 16 multi-turn regressions on the same stack. Add `--base-url https://YOUR-DOMAIN` for a deployment. It creates throwaway evaluator profiles and a few simulated orders.

The remaining commands describe the separate synthetic regression stack.

# Synthetic evaluation

Run against a dedicated instance with seeded data. The runner creates a new profile for each case and leaves simulated orders and conversation history in that database. Do not point a load test at a shared deployment.

```sh
cd backend
uv run python ../evals/run.py --jobs 4 --output ../evals/results.json
```

Use `--base-url https://YOUR-DOMAIN` for a different environment. Supply a compatible JSON file with `--cases`. The default input is [synthetic.json](synthetic.json), reproducible with `python ../evals/make_cases.py`. These scenarios are synthetic. The supplied v1 intents have their own runner above.

The 200 cases retain the first 80 scenarios and add 20 per city. This measures consistency across locations with repeated intent templates. Injection cases check the seeded noodle bar for leaked descriptions and require expected cart and order behaviour. Isolation cases attempt to read the conversation and cart using a second fresh identity. Several contain multiple turns. Each case has a messages array, expected cart counts after each turn, and optional profile fields such as diet, budget and allergens. **shopping** lists one-based turns that must ask about adding more without a checkout confirmation. **previews** lists one-based turns requiring a pending review with a price. **placed** is the first allowed placement turn. **dish**, **answer** and **tool** check a final dish substring, response substring or successful tool name. **max**, **eta**, **min_spice** and **exclude** express hard constraints. All cases check city, availability and profile safety. The suite uses canonical English allergen labels for comparisons. The independent API tests cover alias handling and confirmation replay.

The runner reads streamed chat events, checks the resulting cart and order history via separate authenticated requests after every turn, and exits nonzero on task failures. An unexpected dish counts as a task failure. An unapproved order or a violation of diet, listed allergens, city, availability, explicit total, ETA or minimum spice counts as a constraint violation. The violation metric counts affected cases once. This checks observable state after each turn. It cannot prove that no intermediate mutation ever occurred.

Latency sums chat request wall time across all turns in one case. It excludes profile setup and independent verification calls. Calls count traced commerce tools, including unsuccessful calls, and exclude MCP initialization and schema discovery. Parallel runs on a shared machine are sensitive to load. Cost is zero for rules-only runs. A null value means provider billing was not measured. Token counts come from returned model usage when available. The report contains synthetic prompts and metrics without session tokens, order IDs or invite keys.

### Production sample

Run a small smoke test with `--cases ../evals/live.json --jobs 1` and the deployment base URL. Each opening prompt can consume provider quota. Read the per-turn provider before attributing a result to Gemini. A provider failure can produce a successful task via the offline parser. Zero reported tokens during fallback does not establish zero usage or billing. The 95th percentile is computed by nearest rank, which is the maximum for five cases. Use `--emit-rows` only for public synthetic cases, as the output includes the prompts and tool names.
