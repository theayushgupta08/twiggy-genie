import { toast } from "./toasts";
import { Address } from "./Address";
import { Voice } from "./Voice";
import { Mascot } from "./Mascot";
import { Notice, friendly } from "./feedback";
import { ReplyActions, Steps, type Trace } from "./Reply";
import { Memory } from "./Memory";
import { Group } from "./Extras";
import { useEffect, useState, useRef } from "react";
import {
  Plus,
  Trash2,
  ShoppingBag,
  MessagesSquare,
  MessageCircle,
  SlidersHorizontal,
  Clock3,
  Utensils,
} from "lucide-react";
import type { Dish } from "./menu";
import type { useBasket } from "./Cart";
import { Languages, Prices } from "./Mark";
import { Thinking } from "./Thinking";
import { Loader } from "./Loader";
import "./chat.css";

type Turn = {
  needs_address?: boolean;
  language?: "en" | "hi" | "mixed";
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
  counting?: boolean;
  approval?: string;
  choosing?: boolean;
  switch?: { from: string; to: string } | null;
  tools: Trace[];
  usage: { provider: string; reason?: string; failed?: boolean };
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
    ? ["samosa", "Morning bite", "Suggest a veg snack under ₹200"]
    : hour < 16
      ? ["samosa", "Lunch under ₹350", "Suggest a veg lunch under ₹350"]
      : ["samosa", "Evening snack", "Suggest a veg snack under ₹200"],
  ["donuts", "Sweet treats", "Suggest a dessert under ₹300"],
];
/* Tools that change the cart, so the panel can follow along mid-reply. */
const cartTools = new Set([
  "add_to_cart",
  "update_cart",
  "remove_from_cart",
  "swap_cart_item",
  "clear_cart",
  "place_order",
]);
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
  const [panel, setPanel] = useState<"chats" | "cart" | "chat">("chat");
  const [listening, listen] = useState(false);
  const [speaking, speak] = useState(false);
  /* A request picked on the home page is shown here until it is sent. */
  const [draft, setDraft] = useState(
    () => sessionStorage.getItem("twiggy:request") || "",
  );
  const [history, setHistory] = useState<History[]>([]);
  const [id, setId] = useState("");
  /* The chat whose permanent deletion is being confirmed, or "all". */
  const [asking, setAsking] = useState("");
  const [erasing, setErasing] = useState(false);
  const [turns, setTurns] = useState<Turn[]>([]);
  const [busy, setBusy] = useState(false);
  const [partial, setPartial] = useState("");
  const [trace, setTrace] = useState<Trace[]>([]);
  const [message, setMessage] = useState("");
  // Only for the mascot. The message itself is a toast.
  const [failed, setFailed] = useState(false);
  function report(text: string) {
    setFailed(true);
    toast(text);
  }
  const [reading, setReading] = useState(-1);
  const scroller = useRef<HTMLDivElement>(null);
  const request = useRef<AbortController | null>(null);
  const last = turns.at(-1);
  // The newest suggestions stay open for a second pick after one is added.
  const shown = last?.choosing
    ? turns.reduce(
        (newest, t, i) => (t.cards?.some((c) => c.option) ? i : newest),
        -1,
      )
    : -1;
  const engaged = !!(busy || turns.length || listening || draft);
  /* Choosing a request on the home page is asking for it: send it once here. */
  useEffect(() => {
    if (!active) return;
    const chosen = sessionStorage.getItem("twiggy:request");
    if (!chosen) return;
    const timer = setTimeout(() => send(chosen), 200);
    return () => clearTimeout(timer);
  }, [active]);
  useEffect(() => {
    if (!active) {
      listen(false);
      speak(false);
    }
    function voice(e: Event) {
      const mode = (e as CustomEvent<string>).detail;
      listen(mode === "listen");
      speak(mode === "speak");
      if (mode !== "speak") setReading(-1);
    }
    window.addEventListener("genie:voice", voice);
    return () => window.removeEventListener("genie:voice", voice);
  }, [active]);

  async function load() {
    const r = await fetch("/api/chat");
    if (!r.ok) throw Error();
    setHistory(await r.json());
  }
  useEffect(() => {
    load().catch(() => report("History unavailable."));
    return () => request.current?.abort();
  }, []);
  useEffect(() => {
    const box = scroller.current;
    if (!box || (!turns.length && !busy)) return;
    // Show a new reply from its first line. A decision needs its buttons in view.
    const deciding = last?.pending || last?.shopping || last?.needs_address;
    const start = [...box.querySelectorAll<HTMLElement>(".mine")].at(-1);
    box.scrollTop =
      !start || (deciding && !busy)
        ? box.scrollHeight
        : box.scrollTop +
          start.getBoundingClientRect().top -
          box.getBoundingClientRect().top -
          8;
    if (!last?.order_id || busy) return;
    // The tracking bar appears above and shrinks this box. Keep the end in view.
    const follow = new ResizeObserver(() => {
      box.scrollTop = box.scrollHeight;
    });
    follow.observe(box);
    return () => follow.disconnect();
  }, [turns, busy, trace, panel, active]);
  function read(index: number, text: string) {
    const stop = reading === index;
    window.dispatchEvent(
      new CustomEvent("genie:read", { detail: stop ? "" : text }),
    );
    setReading(stop ? -1 : index);
  }
  /** Delete one chat, or every chat, from the server for good. */
  async function erase(value: string) {
    const all = value === "all";
    setErasing(true);
    setFailed(false);
    try {
      const r = await fetch("/api/chat" + (all ? "" : "/" + value), {
        method: "DELETE",
        headers: { "X-Twiggy": "web" },
      });
      // Already gone, for example deleted in another tab, is the same result.
      if (!r.ok && r.status !== 404) throw Error();
      setHistory((old) => (all ? [] : old.filter((h) => h.id !== value)));
      if (all || value === id) {
        setTurns([]);
        setId("");
        setDraft("");
      }
      setAsking("");
      toast(all ? "All chats deleted." : "Chat deleted.", "done");
      void load().catch(() => {});
    } catch {
      toast("Couldn’t delete. Nothing was removed. Please try again.");
    } finally {
      setErasing(false);
    }
  }
  async function resume(value: string) {
    setBusy(true);
    setFailed(false);
    try {
      const res = await fetch("/api/chat/" + value);
      if (!res.ok) throw Error();
      setTurns(await res.json());
      setDraft("");
      setPanel("chat");
      setId(value);
    } catch {
      report("Unable to reopen this chat.");
    } finally {
      setBusy(false);
    }
  }
  async function send(text: string, spoken?: string) {
    if (!text.trim() || busy || erasing) return;
    const ctrl = new AbortController();
    request.current = ctrl;
    sessionStorage.removeItem("twiggy:request");
    setFailed(false);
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
          if (event.tool) {
            setTrace((old) => [...old, event.tool]);
            if (event.tool.ok && cartTools.has(event.tool.name))
              void cart.refresh();
          }
          if (event.turn) {
            complete = true;
            if (event.turn.placed) {
              window.dispatchEvent(new Event("twiggy:placed"));
              orders();
            }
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
        report(
          friendly(err, "Check your cart and orders before trying again."),
        );
    } finally {
      setBusy(false);
      setMessage("");
      if (!ctrl.signal.aborted) void cart.refresh();
    }
  }
  return (
    <div className="genieGrid" data-panel={panel}>
      <div className="panelTabs">
        <button
          aria-pressed={panel === "chats"}
          onClick={() => setPanel("chats")}
        >
          <MessagesSquare size={16} /> Chats
        </button>
        <button
          aria-pressed={panel === "chat"}
          onClick={() => setPanel("chat")}
        >
          <MessageCircle size={16} /> Genie
        </button>
        <button
          aria-pressed={panel === "cart"}
          onClick={() => setPanel("cart")}
        >
          <ShoppingBag size={16} /> Cart
        </button>
        <button onClick={() => menu()}>
          <Utensils size={16} /> Menu
        </button>
      </div>
      <aside className="threads" aria-label="Chat history">
        <button
          className="startChat"
          disabled={busy}
          onClick={() => {
            setTurns([]);
            setId("");
            setDraft("");
            setFailed(false);
            setPanel("chat");
            requestAnimationFrame(() =>
              document
                .querySelector<HTMLInputElement>(".composer input")
                ?.focus(),
            );
          }}
        >
          <Plus size={17} />
          New chat
        </button>
        <h2>Recent chats</h2>
        {!history.length && <p>Your conversations will appear here.</p>}
        {history.map((h) =>
          asking === h.id ? (
            <Confirm
              key={h.id}
              question={`Delete “${h.title}” forever?`}
              busy={busy || erasing}
              yes={() => void erase(h.id)}
              no={() => setAsking("")}
            />
          ) : (
            <div className="thread" key={h.id}>
              <button
                disabled={busy}
                aria-current={h.id === id ? "true" : undefined}
                title={h.title}
                onClick={() => resume(h.id)}
              >
                <MessageCircle size={16} />
                <span>{h.title}</span>
              </button>
              <button
                className="eraseChat"
                disabled={busy || erasing}
                aria-label={"Delete chat: " + h.title}
                title="Delete chat"
                onClick={() => {
                  setAsking(h.id);
                }}
              >
                <Trash2 size={16} />
              </button>
            </div>
          ),
        )}
        {asking === "all" ? (
          <Confirm
            question="Delete all your chats forever?"
            busy={busy || erasing}
            yes={() => void erase("all")}
            no={() => setAsking("")}
          />
        ) : (
          history.length > 1 && (
            <button
              className="eraseAll"
              disabled={busy || erasing}
              onClick={() => {
                setAsking("all");
              }}
            >
              <Trash2 size={16} /> Delete all chats
            </button>
          )
        )}
      </aside>
      <div className={"conversation" + (engaged ? " engaged" : "")}>
        <div className="threadTitle">
          {history.find((h) => h.id === id)?.title ||
            turns[0]?.message ||
            "Twiggy Genie"}
        </div>
        <div className="stage">
          <Mascot
            mood={
              listening
                ? "listening"
                : speaking
                  ? "speaking"
                  : busy
                    ? "thinking"
                    : failed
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
        <div className="transcript" ref={scroller}>
          {!turns.length && !busy && !engaged && (
            <div className="welcome">
              <small>
                Good{" "}
                {hour < 12 ? "morning" : hour < 17 ? "afternoon" : "evening"}
              </small>
              <h1>
                What’s the <em>order?</em>
              </h1>
              <p>
                Talk to me in <Languages />.
              </p>
              <p>
                You’ll see everything, with the{" "}
                <b className="key">full price</b>, before I order.
              </p>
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
                <Steps tools={t.tools} provider={t.usage.provider} />
                <p>
                  <Prices text={t.answer} />
                </p>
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
                            {d.quantity > 1 && d.quantity + " × "}
                            {d.name} · ₹{d.quantity * d.price_inr}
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
                        {d.option && i === shown && !busy && (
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
                <ReplyActions
                  text={t.answer}
                  reading={reading === i && speaking}
                  canRead={!busy && !last?.needs_address}
                  read={() => read(i, t.answer)}
                  edit={() => {
                    setDraft(t.message);
                    document
                      .querySelector<HTMLInputElement>(
                        '[aria-label="Message Genie"]',
                      )
                      ?.focus();
                  }}
                  again={
                    i !== turns.length - 1 || busy
                      ? undefined
                      : t.usage.failed
                        ? { label: "Try again", run: () => send(t.message) }
                        : t.cards?.some((c) => c.option)
                          ? {
                              label: "Other options",
                              run: () => send("Show other options"),
                            }
                          : undefined
                  }
                />
              </div>
            </div>
          ))}
          {busy && message && (
            <>
              <div className="mine">{message}</div>
              {!partial && <Loader small />}
              <div role="status">
                <Steps tools={trace} />
                {partial || <Thinking message={message} />}
              </div>
            </>
          )}
          {last?.order_id && (
            <LiveOrder key={last.order_id} id={last.order_id} open={orders} />
          )}
          {!busy && last?.switch && (
            <div className="consent">
              <button onClick={() => send("Keep my order")}>
                Keep {last.switch.from}
              </button>
              <button onClick={() => send("Switch restaurant")}>
                Switch to {last.switch.to}
              </button>
            </div>
          )}
          {!busy && last?.counting && (
            <div className="howMany" role="group" aria-label="How many?">
              {[1, 2, 3, 4, 5].map((n) => (
                <button key={n} onClick={() => send(String(n))}>
                  {n}
                </button>
              ))}
            </div>
          )}
          {!busy && last?.shopping && (
            <div className="consent">
              <button onClick={() => send("Review my order")}>
                Review my order
              </button>
              <button onClick={() => send("yes")}>Add something else</button>
            </div>
          )}
          {!busy && last?.needs_address && (
            <>
              {" "}
              <Address
                key={id}
                delivery={cart.delivery}
                resume={() => void send("Review my order")}
              />
              <div className="consent">
                <button onClick={() => void send("no")}>Keep shopping</button>
              </div>
            </>
          )}
          {!busy && last?.pending && (
            <span className="stamp">Waiting for your yes</span>
          )}
          {last?.pending && cart.delivery.profile?.address && (
            <p className="deliveryTo">
              Deliver to{" "}
              <b className="key">
                {cart.delivery.profile.address} · {cart.delivery.profile.city}
              </b>
              {cart.basket && (
                <>
                  <br />
                  Total <b className="key">₹{cart.basket.total_inr}</b>
                </>
              )}
            </p>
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
        </div>
        {!last?.needs_address && (
          <Voice
            text={draft}
            submit={() => void send(draft)}
            language={last?.language}
            draft={setDraft}
            reply={last?.answer || ""}
            menu={menu}
            active={active && panel === "chat"}
            busy={busy}
            turn={turns.length}
            names={(turns[shown]?.cards ?? []).map((c) => c.name)}
            stage={
              last?.pending
                ? last.approval
                  ? "approval"
                  : "placement"
                : last?.switch
                  ? "switch"
                  : last?.shopping
                    ? "shopping"
                    : "search"
            }
            send={send}
          />
        )}
      </div>
      <aside className="cartRail">
        <h2 className="cartTitle">
          <ShoppingBag size={21} /> Your cart
        </h2>
        {!cart.basket ? (
          cart.busy ? (
            <Loader label="Loading your cart" />
          ) : (
            <p>
              Your cart didn’t load.{" "}
              <button onClick={() => void cart.refresh()}>Try again</button>
            </p>
          )
        ) : !cart.basket.items.length ? (
          <p>Add a dish in chat or explore the menu.</p>
        ) : (
          <>
            {cart.basket.items.map((i) => (
              <div className="railLine" key={i.dish.id}>
                <span>
                  {i.dish.name}
                  <b>₹{i.subtotal_inr}</b>
                </span>
                <span className="stepper">
                  <button
                    disabled={busy || cart.busy}
                    aria-label={
                      (i.quantity > 1 ? "One less " : "Remove ") + i.dish.name
                    }
                    onClick={() => cart.change(i.dish.id, i.quantity - 1)}
                  >
                    −
                  </button>
                  <output aria-label={"Quantity of " + i.dish.name}>
                    {i.quantity}
                  </output>
                  <button
                    disabled={busy || cart.busy || i.quantity >= 99}
                    aria-label={"One more " + i.dish.name}
                    onClick={() => cart.change(i.dish.id, i.quantity + 1)}
                  >
                    +
                  </button>
                </span>
              </div>
            ))}
            <h3 className="railTotal">
              Total <span>₹{cart.basket.total_inr}</span>
            </h3>
            {cart.basket.over_budget && <p>Above your saved budget</p>}
            <button onClick={() => cart.open()}>Review cart</button>
          </>
        )}
        <button
          onClick={() => window.dispatchEvent(new Event("twiggy:account"))}
        >
          <SlidersHorizontal size={16} />
          Edit profile
        </button>
        {cart.basket && <Memory />}
        {cart.basket && (
          <Group setSharing={cart.setSharing} refresh={cart.refresh} />
        )}
        <button onClick={orders}>
          <Clock3 size={16} />
          Order history
        </button>
      </aside>
    </div>
  );
}

function Confirm({
  question,
  busy,
  yes,
  no,
}: {
  question: string;
  busy: boolean;
  yes: () => void;
  no: () => void;
}) {
  return (
    <div className="confirmErase" role="group" aria-label={question}>
      <p>{question} This can’t be undone. Your orders stay.</p>
      <button className="danger" disabled={busy} onClick={yes}>
        Delete
      </button>
      <button autoFocus disabled={busy} onClick={no}>
        Cancel
      </button>
    </div>
  );
}

function LiveOrder({ id, open }: { id: string; open: () => void }) {
  const [status, setStatus] = useState("");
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
      <button aria-live="polite" aria-busy={!status} onClick={open}>
        Track order{status && ` · ${status} →`}
      </button>
    </div>
  );
}
