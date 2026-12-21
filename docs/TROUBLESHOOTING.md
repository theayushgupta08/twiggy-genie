# Troubleshooting

| Symptom | What to check |
| --- | --- |
| Blank menu or empty profile | Check /api/health first, then /api/catalogue?city=Bengaluru. Health only confirms the process responds. Verify Supabase is active, the TLS pooler URL is current and the six cities were seeded. |
| MCP 401 | Use a fresh evaluation token as a bearer header. Browser login cookies cannot authenticate an external MCP session. |
| MCP 421 or 403 | Check the exact hostname and origin allowlists on Vercel. Do not use a wildcard for public hosts. |
| Cart write returns 409 | Read the cart. A conflicting idempotency key, stale preview or changed restaurant may need a fresh review. Never retry placement blindly. |
| Checkout requests approval twice | Look for a default budget overrun and a separate total above ₹2,000. Each approval rotates the confirmation ID. |
| Rules fallback | Check the provider reason, free quota and configured model. Wait for a quota reset if needed. A successful chat alone does not confirm a model call. |
| Verification email missing | Check the Auth site URL, sender configuration and allowed recipients. Keep demo access available while configuring delivery. |
| Live updates stopped | Reopen Orders to fetch current status. Browser sleep or a network interruption can pause the event stream. |

For API errors keep the X-Request-ID and UTC timestamp. Share neither session credentials nor the full request body.
