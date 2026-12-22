import { ArrowRight } from "lucide-react";
import { useState } from "react";
import "./brand.css";
/* Each slip lists only the limits Genie's own parser reads from that sentence. */
const slips = [
  {
    lang: "en",
    name: "English",
    say: "Something spicy and veg under ₹300, no peanuts, in 30 minutes",
    rules: [
      ["Diet", "Vegetarian"],
      ["Spend", "Under ₹300"],
      ["Leave out", "Peanuts"],
      ["Arrive in", "30 min"],
    ],
  },
  {
    lang: "hi-Latn",
    name: "Hinglish",
    say: "200 ke andar veg dinner chahiye, 40 minute mein",
    rules: [
      ["Diet", "Vegetarian"],
      ["Spend", "Up to ₹200"],
      ["Arrive in", "40 min"],
    ],
  },
  {
    lang: "hi",
    name: "हिन्दी",
    say: "मुझे 250 से कम में जैन खाना चाहिए",
    rules: [
      ["Diet", "Jain"],
      ["Spend", "Under ₹250"],
    ],
  },
];
const rules = [
  [
    "Allergies stay on the ticket",
    "Mention one once and it applies for the whole chat. If the menu can’t confirm a dish is safe, Genie won’t offer it.",
  ],
  [
    "You see the bill first",
    "Every item, the address and the total come back to you for review. A changed cart needs a new review.",
  ],
  [
    "Big orders need a second yes",
    "Going over your budget, or past ₹2,000, needs its own approval before you can place the order.",
  ],
];
export function Landing({
  start,
}: {
  start: (menu: boolean, request?: string) => void;
}) {
  const [copied, setCopied] = useState(false);
  const mcp = location.origin + "/mcp";
  return (
    <div className="landing">
      <div className="pass">
        <h1>Nothing cooks until you say so.</h1>
        <p>
          Tell Genie what you feel like eating. It writes the order up as a
          ticket, checks it against your diet, allergies and budget, then waits
          for your yes.
        </p>
        <div className="passActions">
          <button onClick={() => start(false)}>Start an order</button>
          <button onClick={() => start(true)}>Browse the menu</button>
        </div>
        <div className="orderRail" role="group" aria-label="Example requests">
          {slips.map((s) => (
            <button
              className="slip"
              key={s.lang}
              onClick={() => start(false, s.say)}
            >
              <span className="slipTop">{s.name}</span>
              <q lang={s.lang}>{s.say}</q>
              <span className="slipRules">
                {s.rules.map(([k, v]) => (
                  <span key={k}>
                    {k} <b>{v}</b>
                  </span>
                ))}
              </span>
              <span className="stamp">Waiting for your yes</span>
              <span className="slipUse">
                Use this request <ArrowRight size={16} />
              </span>
            </button>
          ))}
        </div>
      </div>
      <div className="houseRules">
        <h2>House rules Genie can’t skip</h2>
        <dl>
          {rules.map(([title, text]) => (
            <div key={title}>
              <dt>{title}</dt>
              <dd>{text}</dd>
            </div>
          ))}
        </dl>
      </div>
      <div className="anywhere">
        <div>
          <h2>Order from your own assistant</h2>
          <p>
            Genie is also an MCP server. Connect an assistant that accepts a
            bearer token and it gets the same menu, cart and checks.{" "}
            <a href="/developers">See the 14 tools</a>
          </p>
        </div>
        <div className="endpoint">
          <code>{mcp}</code>
          <button
            onClick={() =>
              navigator.clipboard.writeText(mcp).then(
                () => setCopied(true),
                () => {},
              )
            }
          >
            <span aria-live="polite">{copied ? "Copied" : "Copy address"}</span>
          </button>
        </div>
      </div>
      <p className="cities">
        Serving Bengaluru, Chennai, Delhi, Hyderabad, Mumbai and Pune. This is a
        demo: no payment or real delivery.
      </p>
    </div>
  );
}
