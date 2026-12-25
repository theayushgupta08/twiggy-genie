import { toast } from "./toasts";
import { useEffect, useState, type FormEvent } from "react";
import { Check } from "lucide-react";
import { friendly } from "./feedback";
import { Loader } from "./Loader";
import "./connect.css";

type Asking = { name: string; returns_to: string };
async function api(path: string, body?: unknown) {
  const r = await fetch("/api/" + path, {
    method: body === undefined ? "GET" : "POST",
    headers: { "X-Twiggy": "web", "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const data = await r.json().catch(() => ({}));
  if (!r.ok)
    throw Error(typeof data.detail === "string" ? data.detail : "Failed");
  return data;
}

/** Sign in, then allow or refuse an assistant that wants to order for you. */
export function Connect() {
  const [asking, setAsking] = useState<Asking>();
  const [broken, setBroken] = useState(false);
  const [kind, setKind] = useState<string | null>();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [signup, setSignup] = useState(false);
  // The button that was pressed, so only that one shows it is working.
  const [working, setWorking] = useState("");
  const busy = !!working;
  const query = new URLSearchParams(location.search);
  const theme = localStorage.getItem("twiggy-theme") === "dark";
  useEffect(() => {
    document.documentElement.dataset.theme = theme ? "dark" : "light";
    document.title = "Connect to Twiggy Genie";
    api("oauth/request" + location.search)
      .then(setAsking)
      .catch(() => setBroken(true));
    api("profile")
      .then((p) => setKind(p.kind))
      .catch(() => setKind(null));
  }, [theme]);
  async function run(button: string, work: () => Promise<void>) {
    setWorking(button);
    try {
      await work();
    } catch (error) {
      toast(friendly(error, "We couldn’t finish that. Please try again."));
    }
    setWorking("");
  }
  const enter = (action: string, body: unknown = {}) =>
    run(action === "demo" ? "demo" : "submit", async () => {
      const result = await api("auth/" + action, body);
      if (result.status === "confirm_email") {
        setSignup(false);
        toast("Confirm your email, then come back here and sign in.", "info");
        return;
      }
      setPassword("");
      setKind((await api("profile")).kind);
    });
  function submit(e: FormEvent) {
    e.preventDefault();
    void enter(signup ? "signup" : "login", { email, password });
  }
  const allow = () =>
    run("allow", async () => {
      const { redirect } = await api(
        "oauth/approve",
        Object.fromEntries(query.entries()),
      );
      location.assign(redirect);
    });
  function refuse() {
    const back = new URL(query.get("redirect_uri")!);
    back.searchParams.set("error", "access_denied");
    back.searchParams.set("iss", location.origin);
    if (query.has("state")) back.searchParams.set("state", query.get("state")!);
    location.assign(back);
  }
  if (broken)
    return (
      <main className="connect">
        <img src="/genie.svg" alt="" />
        <h1>This link doesn’t work</h1>
        <p>
          Start again from your assistant’s settings. If it keeps happening, the
          assistant sent details Genie can’t accept.
        </p>
        <a href="/developers">How to connect an assistant</a>
      </main>
    );
  if (!asking || kind === undefined)
    return (
      <main className="connect">
        <Loader label="Opening Twiggy Genie" />
      </main>
    );
  const name = asking.name || "An assistant";
  return (
    <main className="connect">
      <img src="/genie.svg" alt="" />
      <h1>
        Connect <em>{name}</em> to Twiggy Genie
      </h1>
      <p>
        It will send you back to <b className="key">{asking.returns_to}</b>.
        Continue only if you started this there.
      </p>
      {kind ? (
        <>
          <ul>
            <li>
              <Check size={18} aria-hidden="true" /> Search the menu using your
              diet, allergies and budget
            </li>
            <li>
              <Check size={18} aria-hidden="true" /> See your orders and change
              your cart
            </li>
            <li>
              <Check size={18} aria-hidden="true" /> Place or cancel demo
              orders. No payment is real
            </li>
          </ul>
          <button
            className="primary"
            disabled={busy}
            aria-busy={working === "allow"}
            onClick={allow}
          >
            Allow
          </button>
          <button disabled={busy} onClick={refuse}>
            Don’t allow
          </button>
          <small>
            {kind === "member"
              ? "You’re signed in to your account. To disconnect later, open Profile and choose Sign out everywhere."
              : "You’re using a demo account, so this connection ends within a day."}
          </small>
          <button
            className="switch"
            disabled={busy}
            aria-busy={working === "logout"}
            onClick={() =>
              run("logout", async () => {
                await api("auth/logout", {});
                setKind(null);
              })
            }
          >
            Use a different account
          </button>
        </>
      ) : (
        <form onSubmit={submit}>
          <label>
            Email
            <input
              type="email"
              autoComplete="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
            />
          </label>
          <label>
            Password
            <input
              type="password"
              autoComplete={signup ? "new-password" : "current-password"}
              minLength={8}
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
            />
          </label>
          <button
            className="primary"
            disabled={busy}
            aria-busy={working === "submit"}
          >
            {signup ? "Create account" : "Sign in"}
          </button>
          <button
            type="button"
            className="demo"
            disabled={busy}
            aria-busy={working === "demo"}
            onClick={() => enter("demo")}
          >
            Try a demo account
          </button>
          <button
            type="button"
            className="switch"
            onClick={() => setSignup(!signup)}
          >
            {signup ? "I already have an account" : "New here? Create account"}
          </button>
        </form>
      )}
    </main>
  );
}
