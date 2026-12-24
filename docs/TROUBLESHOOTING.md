# Troubleshooting

| Symptom | What to check |
| --- | --- |
| Every page returns 500 but `/api/health` is ok | The database is unreachable or out of connections. Read the function log in Vercel. Then check in Supabase that the project is active and restart it if its connections are used up. |
| Blank menu or empty profile | Check /api/health first, then /api/catalogue?city=Bengaluru. Health only confirms the process responds. Verify Supabase is active, the TLS pooler URL is current and the six cities were seeded. |
| MCP 401 | Expected before sign-in: the reply tells the assistant where to sign in. If it persists, disconnect and connect again, or use a fresh evaluation token as a bearer header. Browser login cookies cannot authenticate an external MCP session. |
| “This link doesn’t work” on `/connect` | The assistant changed its redirect address or registered long ago. Remove it from the assistant and add it again. |
| “This plugin tool is not enabled” in ChatGPT | A button on a card was not allowed to call the tool. Refresh the app in ChatGPT’s settings so it reads the current tool list, then start a new chat. Asking in words does not use the button. Approving, placing and cancelling always happen in the conversation. |
| MCP 421 or 403 | Check the exact hostname and origin allowlists on Vercel. Do not use a wildcard for public hosts. |
| Cart write returns 409 | Read the cart. A conflicting idempotency key, stale preview or changed restaurant may need a fresh review. Never retry placement blindly. |
| Checkout requests approval twice | Look for a default budget overrun and a separate total above ₹2,000. Each approval rotates the confirmation ID. |
| Rules fallback | Check the provider reason, free quota and configured model. Wait for a quota reset if needed. A successful chat alone does not confirm a model call. |
| Verification email missing | Check the Auth site URL, sender configuration and allowed recipients. Keep demo access available while configuring delivery. |
| Live updates stopped | Reopen Orders to fetch current status. Browser sleep or a network interruption can pause the event stream. |

For API errors keep the X-Request-ID and UTC timestamp. Share neither session credentials nor the full request body.

## Confirm Gemini is answering

From backend, run `TWIGGY_URL=https://twiggy-genie-ag08.vercel.app uv run python ../scripts/latency.py --require-gemini`. This uses one isolated cart preview and exits unsuccessfully on fallback or missing token usage. It does not place an order. Keep billing disabled.

A temporary connection failure, response timeout or 500, 502, 503 or 504 response allows a single retry unless the server specifies a wait. For Gemini 3.1 Flash-Lite and 3.5 Flash-Lite this retry switches to the other [free-tier text model](https://ai.google.dev/gemini-api/docs/pricing). Other model settings retry the configured model. The UI reports the model that completed extraction. A timed-out call may still consume quota. Token counts include only responses received. Quota errors and permanent failures go directly to rules. If the reason indicates access, key or model configuration, verify the production variables against the free project in AI Studio and redeploy. Never copy the API key into chat or issue reports.
