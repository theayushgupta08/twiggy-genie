import { toast } from "./toasts";
import { useState } from "react";
import {
  Check,
  CircleAlert,
  Copy,
  Pencil,
  RotateCcw,
  Share2,
  Square,
  Volume2,
} from "lucide-react";
import { detailed } from "./Comfort";

export type Trace = {
  name: string;
  ms: number;
  ok: boolean;
  args?: Record<string, unknown>;
};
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
function describe(t: Trace) {
  // A review that needs an address is a question, not a failure.
  if (!t.ok && t.name === "preview_order") return "Checked your order details";
  return t.ok
    ? actions[t.name] || "Checked your request"
    : "Couldn’t complete a step";
}

/** Each tool call in plain words. Names, inputs and the model are opt-in. */
export function Steps({
  tools,
  provider,
}: {
  tools: Trace[];
  provider?: string;
}) {
  const details = detailed();
  if (!tools.length) return null;
  if (!details)
    return (
      <ul className="steps" aria-label="What Genie did">
        {[...new Map(tools.map((t) => [describe(t), t]))].map(([step, t]) => (
          <li key={step}>
            {t.ok || t.name === "preview_order" ? (
              <Check size={14} aria-hidden="true" />
            ) : (
              <CircleAlert size={14} aria-hidden="true" />
            )}{" "}
            {step}
          </li>
        ))}
      </ul>
    );
  return (
    <div className="trace" role="group" aria-label="Tool calls">
      {tools.map((t, i) => (
        <details key={i}>
          <summary>
            <span aria-hidden="true">{t.ok ? "✓" : "!"}</span>
            <code>{t.name}</code>
            <span>{describe(t)}</span>
            <small>{t.ms} ms</small>
          </summary>
          <pre>
            {t.args && Object.keys(t.args).length
              ? JSON.stringify(t.args, null, 2)
              : "No inputs"}
          </pre>
        </details>
      ))}
      {provider && <small>Understood by {provider}</small>}
    </div>
  );
}

/** Copy, read aloud, edit and share on every reply, plus a retry when it helps. */
export function ReplyActions({
  text,
  reading,
  canRead,
  read,
  edit,
  again,
}: {
  text: string;
  reading: boolean;
  canRead: boolean;
  read: () => void;
  edit: () => void;
  again?: { label: string; run: () => void };
}) {
  const [copied, setCopied] = useState(false);
  return (
    <div className="replyActions" role="group" aria-label="Reply actions">
      <button
        aria-label={copied ? "Copied" : "Copy reply"}
        title={copied ? "Copied" : "Copy"}
        onClick={() =>
          navigator.clipboard.writeText(text).then(
            () => {
              setCopied(true);
              setTimeout(() => setCopied(false), 1800);
            },
            () => toast("Couldn’t copy. Select the text instead."),
          )
        }
      >
        {copied ? <Check size={17} /> : <Copy size={17} />}
      </button>
      {"speechSynthesis" in window && (
        <button
          aria-label={reading ? "Stop reading" : "Read aloud"}
          title={reading ? "Stop reading" : "Read aloud"}
          disabled={!canRead}
          onClick={read}
        >
          {reading ? <Square size={16} /> : <Volume2 size={18} />}
        </button>
      )}
      <button
        aria-label="Edit my message"
        title="Edit my message"
        onClick={edit}
      >
        <Pencil size={16} />
      </button>
      {"share" in navigator && (
        <button
          aria-label="Share reply"
          title="Share"
          onClick={() =>
            navigator
              .share({ title: "Twiggy Genie", text, url: location.origin })
              .catch(() => {})
          }
        >
          <Share2 size={17} />
        </button>
      )}
      {again && (
        <button className="again" onClick={again.run}>
          <RotateCcw size={16} /> {again.label}
        </button>
      )}
    </div>
  );
}
