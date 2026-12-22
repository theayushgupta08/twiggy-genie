# Embed Twiggy Genie

[Try the live widget](https://twiggy-genie-seven.vercel.app/developers#widget) after signing in with a demo account in the same browser. Orders are demonstrations. There is no payment or dispatch.

## Option 1 • Hosted launcher

For a separate website with no shared authentication, load the hosted script as a classic script. Clicking opens Twiggy in its own tab. This keeps the account, address and session on Twiggy. Only include third-party scripts you trust. A regular link to /genie on the hosted site works under strict CSP.

```html
<script defer src="https://twiggy-genie-seven.vercel.app/genie-widget.js"></script>
<twiggy-genie theme="dark" side="left"></twiggy-genie>
```

## Option 2 • Inline chat

Copy [genie-widget.js](../frontend/public/genie-widget.js) and [genie.svg](../frontend/public/genie.svg) to your public root. No build step or external runtime needed. The custom element renders a floating panel inside its shadow root. Permit the local script, image and component style in your CSP. The component uses a style element, so under a strict CSP adapt it to use your host's approved nonce or a separate local stylesheet.

```html
<script defer src="/genie-widget.js"></script>
<twiggy-genie language="hinglish" proxy-path="/my-app/food/chat"></twiggy-genie>
```

- Omit proxy-path when already hosting Twiggy with /api/chat on the same origin. The extension also works with an explicit same-origin proxy when using a hosted script.
- On another application, implement a server route at the supplied path. Require the signed-in host session, validate Origin and X-Twiggy, enforce rate and body limits and resolve a distinct Twiggy user per host account. Only forward message and conversation_id in JSON to POST /api/chat. Authenticate upstream with that user's server-held Twiggy bearer. Never use one shared token, the assessment token endpoint for real customers, or an API key in the browser.
- Return 401 for missing login. The widget points to /login. Stream text/event-stream without caching, buffering, or transforming event boundaries. Strip cookies and private upstream headers. Keep CSP framing restrictions intact. The widget refuses redirects or cross-origin requests.
- Reset on logout or user change with document.querySelector('twiggy-genie').reset(). This clears local chat and aborts reads. It does not cancel an order or revoke the host session. The element also exposes open() and close().
- Options include theme (light or dark), side (left or right) and language (en, hi, hinglish). Language controls widget labels. Replies follow the conversation. Listen for twiggy-update with boolean shopping, pending and placed fields. Refresh authoritative data from the server before taking action. DOM events are informational.
- Keep the visible checkout steps. An edit invalidates the old preview. A server-side approval can be required for a budget exception and again for a high total. On network interruption check order history before retrying.

## React

Add the script once and copy [GenieWidget.tsx](../frontend/src/GenieWidget.tsx) into your app. Render it only in the signed-in portion, keyed by the current account so logout clears the transcript.

```tsx
<GenieWidget key={account.id} theme="dark" language="hi"
  proxyPath="/my-app/food/chat"
  onUpdate={({ placed }) => { if (placed) refreshOrders() }} />
```
