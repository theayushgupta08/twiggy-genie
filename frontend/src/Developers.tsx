import { TechnicalDetails } from "./Comfort";
import { GenieWidget } from "./GenieWidget";
import { useEffect, useState } from "react";
type Tool = {
  name: string;
  description: string;
  inputSchema: object;
  outputSchema: object;
};

export function Developers() {
  const [tools, setTools] = useState<Tool[]>();
  const [query, search] = useState("");
  const [token, setToken] = useState("");
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState("");
  const [show, reveal] = useState(false);
  const base = location.origin;
  const endpoint = base + "/mcp";
  const profile = {
    diet: "veg",
    allergens: ["peanut"],
    city: "Bengaluru",
    budget: 500,
  };
  useEffect(() => {
    document.title = "MCP developer guide · Twiggy Genie";
    fetch("/api/tools")
      .then((r) => {
        if (!r.ok) throw Error();
        return r.json();
      })
      .then(setTools)
      .catch(() => setTools([]));
  }, []);
  async function copy(value: string) {
    try {
      await navigator.clipboard.writeText(value);
      setNote("Copied. Keep bearer tokens private.");
    } catch {
      setNote("Clipboard unavailable. Select the text and copy manually.");
    }
  }
  async function session() {
    setBusy(true);
    setNote("");
    try {
      const r = await fetch(token ? "/api/auth/logout" : "/api/eval/token", {
        method: "POST",
        credentials: "omit",
        headers: token
          ? { Authorization: "Bearer " + token }
          : { "Content-Type": "application/json" },
        body: token ? undefined : JSON.stringify(profile),
      });
      if (!r.ok && !(token && r.status === 401)) throw Error();
      setToken(token ? "" : (await r.json()).token);
      reveal(false);
      setNote(
        token
          ? "Token revoked."
          : "Token ready. Keep this page open to revoke it.",
      );
    } catch {
      setNote(
        token
          ? "Could not revoke. Retry before leaving this page."
          : "Could not create a token. Wait a minute and retry.",
      );
    } finally {
      setBusy(false);
    }
  }
  const config = {
    mcpServers: {
      twiggy: {
        url: endpoint,
        headers: { Authorization: "Bearer YOUR_TOKEN" },
      },
    },
  };
  const filtered = tools?.filter((t) =>
    (t.name + " " + t.description).toLowerCase().includes(query.toLowerCase()),
  );
  return (
    <main className="lab">
      <a href="/">
        <img className="labLogo" alt="" src="/genie.svg" /> Twiggy Genie
      </a>{" "}
      · <a href="/evaluations">Evaluation results</a>
      <h1>Connect to Twiggy MCP</h1>
      <p>
        Try a demo order from a client supporting Streamable HTTP and bearer
        headers. No payment or real delivery is involved.
      </p>
      <code>{endpoint}</code>
      <h2>1. Create a test user</h2>
      <p>
        Each token gets an isolated vegetarian profile in Bengaluru with a
        peanut allergy and a ₹500 default budget. Tokens expire after 24 hours.
        This page keeps the token in memory only. Closing the tab hides it
        without revoking access.
      </p>
      <div className="switches">
        <button onClick={session} disabled={busy}>
          {token ? "Revoke token" : "Generate test token"}
        </button>
        {token && (
          <>
            <button onClick={() => reveal(!show)}>
              {show ? "Hide" : "Show"} token
            </button>
            <button onClick={() => copy(token)}>Copy token</button>
          </>
        )}
      </div>
      {token && <code>{show ? token : "••••••••••••••••"}</code>}
      <p role="status">{note}</p>
      <details>
        <summary>Generate with curl instead</summary>
        <pre>{`curl -fsS '${base}/api/eval/token' -H 'Content-Type: application/json' -d '${JSON.stringify(profile)}'`}</pre>
      </details>
      <h2>2. Connect a client</h2>
      <p>
        In MCP Inspector choose Streamable HTTP, paste the endpoint and set the
        Authorization header to Bearer followed by a space and your token.
        Connect and select List Tools, then try view_cart.
      </p>
      <details>
        <summary>Cursor configuration</summary>
        <p>
          Replace YOUR_TOKEN in your private user settings. Keep credentials out
          of the repository.
        </p>
        <pre>{JSON.stringify(config, null, 2)}</pre>
      </details>
      <details>
        <summary>Inspector CLI</summary>
        <p>Set TOKEN privately in your shell before running this command.</p>
        <pre>{`npx -y @modelcontextprotocol/inspector@2.20.0 --cli ${endpoint} --transport http --method tools/list --header "Authorization: Bearer $TOKEN"`}</pre>
      </details>
      <h2>3. Inspect the tools</h2>
      <p>
        Search for a meal, add it to the cart and call preview_order. Show the
        preview and wait for explicit approval before calling place_order.
        Follow additional confirmation prompts for large totals or budget
        overrides.
      </p>
      <div className="switches">
        <input
          type="search"
          aria-label="Find tools"
          placeholder="Find a tool"
          value={query}
          onChange={(e) => search(e.target.value)}
        />
        <a href="/api/tools">Raw schemas</a>
      </div>
      {!tools ? (
        <p>Loading tools…</p>
      ) : !tools.length ? (
        <p role="alert">Tools unavailable. Reload to retry.</p>
      ) : (
        <p>
          {filtered?.length} of {tools.length} tools
        </p>
      )}
      {filtered?.map((t) => (
        <details key={t.name}>
          <summary>{t.name}</summary>
          <p>{t.description}</p>
          <h3>Input</h3>
          <pre>{JSON.stringify(t.inputSchema, null, 2)}</pre>
          <h3>Output</h3>
          <pre>{JSON.stringify(t.outputSchema, null, 2)}</pre>
        </details>
      ))}
      <section>
        <h2>See tool calls in chat</h2>
        <p>
          Shoppers see plain steps. Turn this on to see what each step called.
        </p>
        <TechnicalDetails />
      </section>
      <section id="widget">
        <h2>Embed Genie in your app</h2>
        <p>
          Open Ask Genie in the corner to try it with your signed-in account.
          Copy the script and bowl icon to your public directory, then connect
          the chat route to your own sign-in flow.
        </p>
        <pre>
          {
            '<script defer src="/genie-widget.js"></script>\n<twiggy-genie language="en" side="right"></twiggy-genie>'
          }
        </pre>
        <a href="/genie-widget.js" download>
          Download widget
        </a>{" "}
        ·{" "}
        <a href="/genie.svg" download>
          Get icon
        </a>{" "}
        ·{" "}
        <a href="https://github.com/theayushgupta08/twiggy-genie/blob/main/docs/WIDGET.md">
          Setup guide
        </a>
        <GenieWidget
          theme={
            document.documentElement.dataset.theme === "dark" ? "dark" : "light"
          }
        />
      </section>
    </main>
  );
}
