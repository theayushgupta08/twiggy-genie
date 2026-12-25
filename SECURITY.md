# Security and privacy

Use fictional details only. This public assessment simulates checkout. The synthetic menu cannot establish food safety or prevent cross-contamination.

- Use separate Supabase projects for production and untrusted previews. Keep the Data API disabled when using the direct PostgreSQL connection. Run migrations with trusted server credentials.
- Never post tokens, connection strings, cookies, invite links, addresses or chat transcripts in issues. Revoke a leaked session, stop affected invites and rotate provider secrets at the source. Browser sessions and provider sessions have separate lifetimes.
- An MCP bearer token grants full access to that test profile. Generate one per client and revoke it when finished. External assistants must show a preview and obtain consent. Server-side checks cannot prove a human clicked a button in another client.
- Public evaluator registration is intentional. Per-worker limits slow bursts but do not coordinate across serverless instances. Keep provider billing disabled and monitor usage. Review retention with the dry-run command in DEPLOYMENT.md.
- The optional language model receives user messages. Speech recognition may use browser vendor services. Saved favourites and ratings remain on the device and may be visible to other users of that browser.

- Deleting a chat removes its database row immediately. There is no archive flag. Orders are separate records and stay. Text already sent to a model provider follows that provider's retention.
- Push permissions belong to a browser origin. Subscription credentials and generated VAPID private keys must stay in the private database. Never expose conversation state via PostgREST. Only generic status messages appear on the lock screen. Disable alerts before leaving a shared browser.
- The widget runs with the privileges of its host page. Review and pin its source. Keep upstream credentials on the server and reset the widget on account changes. Treat all DOM events as untrusted.

For a suspected vulnerability, use GitHub private vulnerability reporting if enabled or contact the repository owner privately. Provide a minimal reproduction with synthetic data, UTC time and request ID. Do not test against another person's account.
