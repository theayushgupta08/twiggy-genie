# Publish Twiggy Genie

The target is one HTTPS origin on Vercel with Supabase Postgres and Auth. Use a fresh assessment project. Use the free plans only where eligible, check current quotas and keep spending disabled. Free services can pause or throttle. A month of continuous availability is not guaranteed.

## 1. Prepare Supabase

1. Create a free project. Save the database password in a secret manager. Enable email sign-in and set the Auth site URL to your production URL once assigned. Use a separate project from any real customer data.
2. From **Connect**, select the session pooler on port 5432. Copy the connection string, percent-encode the password, use the SQLAlchemy scheme and require TLS. The value should resemble `postgresql+psycopg://postgres.PROJECT:PASSWORD@POOL_HOST:5432/postgres?sslmode=require`.
3. Supply that value privately as `DATABASE_URL` to the migration shell. Apply the schema once from the repository root with Python 3.12 and uv installed.

```sh
cd backend
uv sync --locked
uv run alembic upgrade head
uv run python -m app.seed --input app/v1
```

Production Vercel also installs v1 on the first database connection if R001 is absent. A transaction-scoped PostgreSQL advisory lock serializes concurrent installations. Legacy items remain for historical references. Verify `/api/catalogue` reports `twiggy_v1`. Keep tests and migration downgrades on local databases. Do not expose the database connection or Auth service role in React. The hosted app only needs the publishable key for Auth.

## 2. Import the GitHub repository

Import the repo root in Vercel, choose **Other**, use Node 24, and let vercel.json supply build and output settings. Keep the production branch on main. Use a stable production hostname and restrict preview environments to separate test data.

| Production variable | Value |
| --- | --- |
| DATABASE_URL | TLS connection from step 1 |
| SUPABASE_AUTH_URL | https://PROJECT.supabase.co/auth/v1 |
| SUPABASE_PUBLISHABLE_KEY | Project publishable key |
| MCP_HOSTS | YOUR-DOMAIN,127.0.0.1:8000 |
| MCP_ORIGINS | https://YOUR-DOMAIN |
| GEMINI_API_KEY | Server-only Gemini key for a project with billing disabled. Omit for deterministic mode. |
| GEMINI_MODEL | An available free-tier model with function calling, default gemini-2.5-flash |
| GROQ_API_KEY | Optional server-only Groq key. Groq is tried when Gemini is out of quota, down or returns something unusable. |
| GROQ_MODEL | Optional. A Groq model with strict JSON output, default openai/gpt-oss-20b |
| PRIMARY_MODEL | Optional. `gemini` (default) or `groq`, the provider to try first |

Replace YOUR-DOMAIN with the bare production hostname wherever it occurs. Leave COOKIE_SECURE at the secure default. The loopback host is used by the internal MCP transport. Keep origins and hosts explicit. Native MCP clients may omit Origin. Make the production URL accessible to evaluators without a Vercel login. Configure platform request limits for signup, demo, chat and evaluator endpoints before sharing widely. The evaluator contract intentionally creates accounts without email verification.

The browser sends messages to the same origin. When Gemini is configured, raw ordering messages may go to Google. With a Groq key, messages Gemini cannot answer go to Groq. Use fictional data and check the provider's free-tier data terms. Browser speech recognition may use another external service.

## 3. Verify after deployment

Run from backend with the production HTTPS origin in TWIGGY_URL. This creates two isolated evaluation accounts and simulated orders.

```sh
curl -fsS "$TWIGGY_URL/api/health"
uv run python ../scripts/check_mcp.py
```

Open the root in a fresh browser. Test demo sign-in, an email signup and login, order preview, cancellation, order status reconnect, and a shared link in a second browser. Verify the displayed provider in chat. A rules-fallback response means the model request failed. Confirm that /mcp without a bearer token returns 401. Check that an external client can initialize, list tools and place an approved order. Do not submit a preview URL protected by a Vercel login.

If a release fails, restore a v1-compatible Vercel deployment, retain the database and inspect the failed migration or function logs. Never paste bearer tokens, invite links, passwords or model keys into GitHub issues. Rotate exposed keys promptly. Monitor quotas and inactivity notices during the assessment. Remove synthetic profiles and secrets when evaluation is over.

## Regional performance

The single function region is Mumbai (bom1), targeting India and the recommended Supabase region. Verify the pooler region when provisioning. From backend run `TWIGGY_URL=https://YOUR-DOMAIN uv run python ../scripts/latency.py` to sample three public menu loads and one chat preview without placing. This uses one synthetic profile and may consume a Gemini request. Compare warm and cold samples separately. Only public menu responses have shared cache headers. Checkout always rechecks the database.

## Optional account providers

Core demo, email/password, profile, remember-me and sign-out work without these extra settings. Leave optional providers disabled until configured. Do not switch on billing.

* Set Supabase's Site URL to your stable HTTPS web origin. Before enabling email confirmation, configure a verified SMTP sender that accepts external recipients. In the Supabase recovery template include the one-time code `{{ .Token }}` and instruct the user to enter it in Twiggy. Test with a consenting recipient. Set AUTH_EMAIL_DELIVERY=1 for resend and reset controls once delivery works.
* For Google, enable the Supabase Google provider, configure your Google OAuth client's redirect to the Supabase auth callback and allow the exact https://YOUR-DOMAIN/api/account/callback URL in Supabase. Set PUBLIC_ORIGIN to the HTTPS site origin and AUTH_GOOGLE=1. The application exchanges the authorization code server-side using PKCE.
* For password-confirmed deletion of email accounts only, an optional legacy SUPABASE_SERVICE_ROLE_KEY enables Supabase admin deletion. This highly privileged key must stay in **production server** secrets only. Leave it unset if unnecessary. Demo deletion needs no admin key. Delete on the provider and local cleanup are separate operations. In case of partial failure use a trusted administrator to verify both.
* Redeploy after changing environment variables. Verify sign-up with confirmation, recovery, login and revocation with isolated test users. Auth delivery, OAuth and admin operations require external configuration and are excluded from the default live checks.

## Operational checks

- Vercel responses include X-Request-ID. Correlate this with server logs. Timings for streaming endpoints include stream duration. Logs from the diagnostics middleware contain route templates, status and elapsed time, without raw URLs, tokens, message bodies or addresses. Protect provider logs separately.
- Auth, evaluator, chat and other writes have separate per-minute POST buckets on Vercel (20, 60, 45 and 300 respectively). Keys use the platform client address, with a connection fallback. These are per-worker burst limits. Multiple instances or cold starts can exceed them. Monitor free-tier usage and configure edge rules for sustained traffic. A 429 includes Retry-After.
- Generate one Idempotency-Key per logical cart change, and reuse it only to retry that same change. The API retains the last 64 hashes per profile transactionally. Replays return the current cart. Conflicting reuse returns 409. MCP add and swap accept idempotency_key. For an unknown checkout outcome check order history before requesting another preview.
- With an administrative database connection in backend, run `uv run python -m app.cleanup` to inspect cleanup counts. Review the target and backup first. Explicit `--apply` removes expired reviews and invitations, sessions expired for over a week and expired demo/eval profiles with a session record and no orders. It leaves member profiles and order history intact. Logged-out profiles without session rows require separate review.
- Before schema changes take a private `pg_dump --format=custom` backup using a native Postgres connection. Test `pg_restore --no-owner` into an isolated compatible database. Check Alembic revision, fixture counts and profile isolation there. Supabase Auth and its configuration need separate provider-level recovery. Never commit backups.

## Install and check notifications

- Use HTTPS and open the stable production origin. Choose Install Twiggy, or use the browser's install menu. iPhone and iPad require a supported Home Screen web app for Web Push.
- Sign in and open Orders. Choose **Notify me about deliveries** and approve the browser prompt. Each user receives an automatically generated key pair. No extra environment variable or hosted notification subscription is required.
- Place a demo order and leave Orders. Check the four updates, including one with the tab closed, then open a notification. Verify the corresponding order appears. With Orders visible, a heartbeat suppresses duplicate device alerts. Test disabling alerts and signing out separately.
- If the browser blocks notifications, allow them for this origin in site settings. Orders stays available without alerts. Subscriptions are session-bound. After changing accounts or signing in again, enable alerts again.
- Vercel uses a 240-second maximum function duration for the short follow-up task. Keep Fluid Compute enabled and watch Hobby usage. No paid scheduler or persistent worker is provisioned. Delivery is best effort. Offline mode never accepts an order.
