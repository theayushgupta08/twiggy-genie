import { toast } from "./toasts";
import { TechnicalDetails } from "./Comfort";
import "./lab.css";
import { GenieWidget } from "./GenieWidget";
import { useEffect, useState } from "react";
import { Loader } from "./Loader";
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
      .catch(() => {
        setTools([]);
        toast("Tools unavailable. Reload to retry.");
      });
  }, []);
  const [copied, setCopied] = useState(false);
  async function copy(value: string) {
    try {
      await navigator.clipboard.writeText(value);
      toast("Copied. Keep bearer tokens private.", "done");
    } catch {
      toast("Clipboard unavailable. Select the text and copy manually.");
    }
  }
  async function session() {
    setBusy(true);
    try {
      const r = await fetch(token ? "/api/auth/logout" : "/api/test-token", {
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
      toast(
        token
          ? "Token revoked."
          : "Token ready. Keep this page open to revoke it.",
        "done",
      );
    } catch {
      toast(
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
      </a>
      <h1>Order from your own assistant</h1>
      <p>
        Give your assistant this address, then sign in when it opens Genie. No
        payment or real delivery is involved.
      </p>
      <div className="switches">
        <code>{endpoint}</code>
        <button
          onClick={() =>
            navigator.clipboard.writeText(endpoint).then(
              () => setCopied(true),
              () => {},
            )
          }
        >
          <span aria-live="polite">{copied ? "Copied" : "Copy address"}</span>
        </button>
      </div>
      <details open>
        <summary>ChatGPT</summary>
        <ol>
          <li>
            On the web, open Settings, then Apps, then Advanced settings, and
            turn on Developer mode. Not every plan has it.
          </li>
          <li>Choose Create app and paste the address.</li>
          <li>Pick OAuth for sign-in and create it.</li>
          <li>Sign in to Genie and choose Allow.</li>
          <li>In a new chat, add the app and ask for food.</li>
        </ol>
      </details>
      <details>
        <summary>Claude</summary>
        <ol>
          <li>Open Settings, then Connectors.</li>
          <li>Choose Add custom connector and paste the address.</li>
          <li>Choose Connect, sign in to Genie and choose Allow.</li>
        </ol>
        <p>In Claude Code, run this, then type /mcp to sign in.</p>
        <pre>{`claude mcp add --transport http twiggy ${endpoint}`}</pre>
      </details>
      <details>
        <summary>Gemini CLI</summary>
        <p>Run this, then type /mcp auth twiggy inside Gemini CLI.</p>
        <pre>{`gemini mcp add --transport http twiggy ${endpoint}`}</pre>
      </details>
      <details>
        <summary>Cursor</summary>
        <p>Add this to your MCP settings, then sign in when Cursor asks.</p>
        <pre>
          {JSON.stringify(
            { mcpServers: { twiggy: { url: endpoint } } },
            null,
            2,
          )}
        </pre>
      </details>
      <p>
        Then try: “Find a veg dinner under ₹300 and show me the order before
        placing it.”
      </p>
      <h2>Test with a token instead</h2>
      <p>For scripts and clients that send their own Authorization header.</p>
      <h3>1. Create a test user</h3>
      <p>
        Each token gets an isolated vegetarian profile in Bengaluru with a
        peanut allergy and a ₹500 default budget. Tokens expire after 24 hours.
        This page keeps the token in memory only. Closing the tab hides it
        without revoking access.
      </p>
      <div className="switches">
        <button onClick={session} disabled={busy} aria-busy={busy}>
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
      <details>
        <summary>Generate with curl instead</summary>
        <pre>{`curl -fsS '${base}/api/test-token' -H 'Content-Type: application/json' -d '${JSON.stringify(profile)}'`}</pre>
      </details>
      <h3>2. Connect a client</h3>
      <p>
        In MCP Inspector choose Streamable HTTP, paste the endpoint and set the
        Authorization header to Bearer followed by a space and your token.
        Connect and select List Tools, then try view_cart.
      </p>
      <details>
        <summary>Configuration file</summary>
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
      <h2>What it can do</h2>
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
        <Loader label="Loading the tools" />
      ) : !tools.length ? (
        <p>The tools didn’t load.</p>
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
