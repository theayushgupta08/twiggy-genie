import { Voice } from "./Voice";
import { Mascot } from "./Mascot";
import { Notice, friendly } from "./feedback";
import { Memory } from "./Memory";
import { Group } from "./Extras";
import { useEffect, useState, useRef } from "react";
import { ArrowUp, Plus, ShoppingBag } from "lucide-react";
import type { Dish } from "./menu";
import type { useBasket } from "./Cart";
import "./chat.css";

type Trace = { name: string; ms: number; ok: boolean };
type Turn = {
  cards?: (Dish & {
    rating: number;
    quantity: number;
    option?: number;
    limit?: number;
    eta_limit?: number;
    excluded?: string[];
  })[];
  message: string;
  answer: string;
  pending: boolean;
  shopping?: boolean;
  approval?: string;
  tools: Trace[];
  usage: { provider: string; reason?: string };
  order_id?: string;
};
type History = { title: string; id: string };
const hour =
  (new Date().getUTCHours() + (new Date().getUTCMinutes() >= 30 ? 6 : 5)) % 24;
const ideas = [
  [
    "curry",
    "Spicy & vegetarian",
    "Order something spicy and veg under ₹300 in 30 minutes, no peanuts",
  ],
  hour < 11
    ? ["samosa", "Morning bite", "Find samosas under ₹200"]
    : hour < 16
      ? ["samosa", "Lunch under ₹350", "Suggest samosas under ₹350"]
      : ["samosa", "Evening snack", "Find samosas under ₹200"],
  ["pizza", "Pizza picks", "Recommend vegetarian pizzas"],
];
const actions: Record<string, string> = {
  view_cart: "Checked your cart",
  search_restaurants: "Found matching dishes",
  get_menu: "Checked the menu",
  add_to_cart: "Added to your cart",
  update_cart: "Updated portions",
  remove_from_cart: "Removed an item",
  swap_cart_item: "Swapped a dish",
  clear_cart: "Cleared your cart",
  preview_order: "Prepared a review",
  approve_order: "Checked your budget",
  place_order: "Placed your order",
  track_order: "Checked your delivery",
  get_order_history: "Checked past orders",
  cancel_order: "Cancelled an order",
};
function TraceList({ tools, provider }: { tools: Trace[]; provider?: string }) {
  return tools.length ? (
    <details>
      <summary>How Genie helped</summary>
      {tools.map((t, i) => (
        <div key={i}>
          {t.ok
            ? "✓ " + (actions[t.name] || "Checked your request")
            : "Couldn’t complete this step"}
        </div>
      ))}
      <details>
        <summary>Developer details</summary>
        {provider && <p>{provider}</p>}
        {tools.map((t, i) => (
          <div key={i}>
            {t.name} · {t.ms} ms
          </div>
        ))}
      </details>
    </details>
  ) : null;
}
export function Chat({
  cart,
  menu,
  active,
  orders,
}: {
  cart: ReturnType<typeof useBasket>;
  orders: () => void;
  menu: (veg?: boolean) => void;
  active: boolean;
}) {
  const [listening, listen] = useState(false);
  const [speaking, speak] = useState(false);
  const [draft, setDraft] = useState("");
  const [history, setHistory] = useState<History[]>([]);
  const [id, setId] = useState("");
  const [turns, setTurns] = useState<Turn[]>([]);
  const [busy, setBusy] = useState(false);
  const [partial, setPartial] = useState("");
  const [trace, setTrace] = useState<Trace[]>([]);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const bottom = useRef<HTMLDivElement>(null);
  const request = useRef<AbortController | null>(null);
  const last = turns.at(-1);
  const engaged = !!(busy || turns.length || listening || draft);
  useEffect(() => {
    if (!active) {
      listen(false);
      speak(false);
    }
    function voice(e: Event) {
      const mode = (e as CustomEvent<string>).detail;
      listen(mode === "listen");
      speak(mode === "speak");
    }
    window.addEventListener("genie:voice", voice);
    return () => window.removeEventListener("genie:voice", voice);
  }, [active]);

  async function load() {
    const r = await fetch("/api/chat");
    if (r.ok) setHistory(await r.json());
  }
  useEffect(() => {
    load().catch(() => setError("History unavailable."));
    return () => request.current?.abort();
  }, []);
  useEffect(() => {
    if (turns.length || busy)
      bottom.current?.scrollIntoView({ block: "nearest" });
  }, [turns, busy, trace]);
  async function resume(value: string) {
    setBusy(true);
    setError("");
    try {
      const res = await fetch("/api/chat/" + value);
      if (!res.ok) throw Error();
      setTurns(await res.json());
      setId(value);
    } catch {
      setError("Unable to reopen this chat.");
    } finally {
      setBusy(false);
    }
  }
  async function send(text: string, spoken?: string) {
    if (!text.trim() || busy) return;
    const ctrl = new AbortController();
    request.current = ctrl;
    setError("");
    setDraft("");
    setMessage(spoken || text);
    setBusy(true);
    setTrace([]);
    setPartial("");
    try {
      const r = await fetch("/api/chat", {
        method: "POST",
        headers: { "Content-Type": "application/json", "X-Twiggy": "web" },
        body: JSON.stringify({ conversation_id: id || null, message: text }),
        signal: ctrl.signal,
      });
      if (!r.ok || !r.body) {
        setDraft(text);
        throw new Notice(
          r.status === 401
            ? "Sign in or try the demo to chat."
            : "Unable to send. Please try again.",
        );
      }
      const reader = r.body.pipeThrough(new TextDecoderStream()).getReader();
      let buf = "",
        complete = false;
      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buf += value;
        const events = buf.split("\n\n");
        buf = events.pop() || "";
        for (const e of events) {
          if (!e.startsWith("data: ")) continue;
          const event = JSON.parse(e.slice(6));
          if (event.id) setId(event.id);
          if (event.delta) setPartial((old) => old + event.delta);
          if (event.tool) setTrace((old) => [...old, event.tool]);
          if (event.turn) {
            complete = true;
            if (event.turn.order_id)
              window.dispatchEvent(new Event("twiggy:placed"));
            setTurns((old) => [
              ...old,
              { ...event.turn, message: spoken || text },
            ]);
          }
        }
      }
      if (!complete)
        throw new Notice("Connection lost. Check your orders before retrying.");
      void load().catch(() => {});
    } catch (err) {
      if (
        !ctrl.signal.aborted &&
        last?.pending &&
        !last.approval &&
        text === "yes"
      )
        orders();
      if (!ctrl.signal.aborted)
        setError(
          friendly(err, "Check your cart and orders before trying again."),
        );
    } finally {
      setBusy(false);
      setMessage("");
      if (!ctrl.signal.aborted) void cart.refresh();
    }
  }
  return (
    <div className="genieGrid">
      <div className={"conversation" + (engaged ? " engaged" : "")}>
        <div className="stage">
          <Mascot
            mood={
              listening
                ? "listening"
                : speaking
                  ? "speaking"
                  : busy
                    ? "thinking"
                    : error
                      ? "unsure"
                      : last?.order_id
                        ? "happy"
                        : last?.pending
                          ? "waiting"
                          : "hello"
            }
          />
          {engaged && (
            <>
              <b>
                {listening
                  ? "Listening…"
                  : speaking
                    ? "Speaking…"
                    : busy
                      ? "Thinking…"
                      : last?.pending
                        ? "Your call"
                        : "Genie"}
              </b>
              <button onClick={() => menu()}>Minimise</button>
            </>
          )}
        </div>
        <div className="chatTools">
          <select
            aria-label="Recent chats"
            value={history.some((x) => x.id === id) ? id : ""}
            disabled={busy}
            onChange={(e) => resume(e.target.value)}
          >
            <option value="" disabled>
              Recent chats
            </option>
            {history.map((h) => (
              <option key={h.id} value={h.id}>
                {h.title}
              </option>
            ))}
          </select>
          <button
            disabled={busy}
            onClick={() => {
              setTurns([]);
              setId("");
              setError("");
              setDraft("");
            }}
          >
            <Plus size={16} />
            New chat
          </button>
        </div>
        <div className="transcript">
          {!turns.length && !busy && !engaged && (
            <div className="welcome">
              <small>
                GOOD{" "}
                {hour < 12 ? "MORNING" : hour < 17 ? "AFTERNOON" : "EVENING"}
              </small>
              <h1>
                What are you <em>craving?</em>
              </h1>
              <p>Tell me your budget, diet and delivery window.</p>
              <div className="moods">
                {[
                  "Surprise me",
                  "Quick bite",
                  "Something comforting",
                  "Bring the heat",
                ].map((label) => (
                  <button key={label} onClick={() => send(label)}>
                    {label}
                  </button>
                ))}
                <button onClick={() => setDraft("Add my usual")}>
                  My usual
                </button>
              </div>
              <div className="ideas">
                {ideas.map(([img, title, prompt]) => (
                  <button key={title} onClick={() => setDraft(prompt)}>
                    <img alt="" src={"/food/" + img + ".jpg"} />
                    <span>{title}</span>
                  </button>
                ))}
              </div>
            </div>
          )}
          {engaged && !turns.length && !busy && (
            <div className="theirs">
              <small>GENIE</small>
              <p>
                {listening ? "I’m listening…" : "What would you like today?"}
              </p>
            </div>
          )}
          {turns.map((t, i) => (
            <div key={i}>
              <div className="mine">{t.message}</div>
              <div className="theirs">
                <small>GENIE</small>
                <TraceList tools={t.tools} provider={t.usage.provider} />
                <p>{t.answer}</p>
                {t.cards?.length ? (
                  <div className="picks">
                    {t.cards.map((d) => (
                      <div className="pick" key={d.id}>
                        <img alt="" src={"/food/" + d.photo + ".jpg"} />
                        <div>
                          <small>
                            {d.restaurant} · ★ {d.rating}
                          </small>
                          <h3>
                            {d.quantity} × {d.name} · ₹
                            {d.quantity * d.price_inr}
                          </h3>
                          <span>
                            {d.jain ? "Jain · " : ""}
                            {d.diet} · Spice {d.spice}/5 · {d.eta_minutes} min
                          </span>
                          <details>
                            <summary>Why this dish?</summary>
                            Matches the profile checked for this request.{" "}
                            {d.limit
                              ? "Checked against ₹" + d.limit + " total. "
                              : ""}
                            {d.eta_limit
                              ? "Within " + d.eta_limit + " min. "
                              : ""}
                            {d.excluded?.length
                              ? "Excluded " + d.excluded.join(", ") + ". "
                              : ""}
                            {d.allergens.length
                              ? "Contains " + d.allergens.join(", ") + "."
                              : "No listed allergens. Check before ordering."}
                          </details>
                        </div>
                        {d.option && i === turns.length - 1 && !busy && (
                          <button
                            aria-label={"Choose " + d.name}
                            onClick={() => send("Add option " + d.option)}
                          >
                            Add +
                          </button>
                        )}
                      </div>
                    ))}
                  </div>
                ) : null}
              </div>
            </div>
          ))}
          {busy && message && (
            <>
              <div className="mine">{message}</div>
              <div role="status">
                {partial ||
                  (trace.length
                    ? trace.map((t, i) => (
                        <div key={i}>
                          {t.ok
                            ? actions[t.name] || "Checking…"
                            : "Checking your request…"}
                        </div>
                      ))
                    : "Genie is checking…")}
                <TraceList tools={trace} />
              </div>
            </>
          )}
          {last?.order_id && (
            <LiveOrder key={last.order_id} id={last.order_id} open={orders} />
          )}
          {!busy && last?.shopping && (
            <div className="consent">
              <button onClick={() => send("yes")}>Add something else</button>
              <button onClick={() => send("Review my order")}>
                Review my order
              </button>
            </div>
          )}
          {!busy && last?.pending && (
            <div className="consent">
              <button onClick={() => send("yes")}>
                {last.approval ? "Approve amount" : "Place order"}
              </button>
              <button onClick={() => send("no")}>Keep shopping</button>
            </div>
          )}
          {last?.pending && (
            <p className="disclosure">
              Demo only. No payment or real delivery.
            </p>
          )}
          {error && <p role="alert">{error}</p>}
          <div ref={bottom} />
        </div>
        <Voice
          draft={setDraft}
          reply={last?.answer || ""}
          menu={menu}
          orders={orders}
          active={active}
          busy={busy}
          turn={turns.length}
          stage={
            last?.pending
              ? last.approval
                ? "approval"
                : "placement"
              : last?.shopping
                ? "shopping"
                : "search"
          }
          cart={() => cart.open()}
          send={send}
        />
        <form
          className="composer"
          onSubmit={(e) => {
            e.preventDefault();
            void send(draft);
          }}
        >
          <input
            value={draft}
            maxLength={1000}
            aria-label="Message Genie"
            placeholder="Ask Genie for a dish…"
            onChange={(e) => setDraft(e.target.value)}
          />
          <button disabled={busy || !draft.trim()} aria-label="Send message">
            <ArrowUp />
          </button>
        </form>
      </div>
      <aside>
        <h2 className="cartTitle">
          <ShoppingBag size={21} /> Your cart
        </h2>
        {!cart.basket ? (
          <p>Sign in or choose a demo account to start ordering.</p>
        ) : !cart.basket.items.length ? (
          <p>Add a dish in chat or explore the menu.</p>
        ) : (
          <>
            {cart.basket.items.map((i) => (
              <p key={i.dish.id}>
                {i.quantity} × {i.dish.name} · ₹{i.subtotal_inr}
              </p>
            ))}
            <h3>Total ₹{cart.basket.total_inr}</h3>
            {cart.basket.over_budget && <p>Above your saved budget</p>}
            <button onClick={() => cart.open()}>Review cart</button>
          </>
        )}
        {cart.basket && <Memory />}
        {cart.basket && (
          <Group setSharing={cart.setSharing} refresh={cart.refresh} />
        )}
        <button onClick={orders}>Order history</button>
      </aside>
    </div>
  );
}

function LiveOrder({ id, open }: { id: string; open: () => void }) {
  const [status, setStatus] = useState("Connecting…");
  useEffect(() => {
    const source = new EventSource("/api/orders/" + id + "/events");
    source.onmessage = ({ data }) => {
      setStatus(data.replaceAll("_", " ").toLowerCase());
      if (["DELIVERED", "CANCELLED"].includes(data)) source.close();
    };
    source.onerror = () => {
      if (source.readyState === EventSource.CLOSED) setStatus("Updates paused");
    };
    return () => source.close();
  }, [id]);
  return (
    <div className="consent">
      <button aria-live="polite" onClick={open}>
        Track order · {status} →
      </button>
    </div>
  );
}
