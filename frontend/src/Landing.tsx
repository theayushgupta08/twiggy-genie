import { ArrowRight } from "lucide-react";
import { useState } from "react";
import { Languages } from "./Mark";
import "./brand.css";
import "./landing.css";
/* Each card lists only the limits Genie's own parser reads from that sentence. */
const requests = [
  {
    lang: "en",
    name: "English",
    say: "Something spicy and veg under ₹300, no peanuts, in 30 minutes",
    rules: ["Vegetarian", "Under ₹300", "No peanuts", "Within 30 min"],
  },
  {
    lang: "hi-Latn",
    name: "Hinglish",
    say: "200 ke andar veg dinner chahiye, 40 minute mein",
    rules: ["Vegetarian", "Up to ₹200", "Within 40 min"],
  },
  {
    lang: "hi",
    name: "हिन्दी",
    say: "मुझे 250 से कम में जैन खाना चाहिए",
    rules: ["Jain", "Under ₹250"],
  },
];
/* Cuisines the menu really has, each with a photo that suits it. */
const cravings = [
  ["curry", "North Indian", "Suggest North Indian food"],
  ["samosa", "Street food", "Suggest street food"],
  ["ramen", "Chinese", "Suggest Chinese food"],
  ["donuts", "Desserts", "Suggest desserts"],
];
const promises = [
  [
    "Allergies are remembered",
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
/* One picture in four layers, so each part can move. */
const scene = [
  ["genie", "", 402, 570],
  ["girl", "", 377, 821],
  ["asks", "भाया, दो सौ के समोसे दे दो.", 324, 227],
  ["answers", "समोसे तो नहीं है मैडम, पानी पूरी चलेगी?", 382, 241],
] as const;
export function Landing({
  start,
}: {
  start: (menu: boolean, request?: string) => void;
}) {
  const [copied, setCopied] = useState(false);
  const mcp = location.origin + "/mcp";
  return (
    <div className="landing">
      <div className="hero">
        <div className="heroText">
          <h1>
            Tell <em>Genie</em> what you’re craving.
          </h1>
          <p className="speak">
            Say it in <Languages />.
          </p>
          <p>
            Genie finds dishes that fit your{" "}
            <b className="key">diet, allergies and budget</b>, and{" "}
            <b className="key">waits for your yes</b> before ordering.
          </p>
          <div className="heroActions">
            <button onClick={() => start(false)}>Start an order</button>
            <button onClick={() => start(true)}>Browse the menu</button>
          </div>
        </div>
        <div className="hello">
          {scene.map(([name, alt, width, height]) => (
            <img
              key={name}
              className={name}
              src={"/scene/" + name + ".webp"}
              alt={alt}
              lang={alt && "hi"}
              width={width}
              height={height}
            />
          ))}
        </div>
      </div>
      <div className="band">
        <h2>What are you in the mood for?</h2>
        <div className="cravings">
          {cravings.map(([photo, name, request]) => (
            <button key={name} onClick={() => start(false, request)}>
              <img className="plate" src={"/food/" + photo + ".jpg"} alt="" />
              {name}
            </button>
          ))}
        </div>
      </div>
      <div className="band">
        <h2>
          Say it <em>your way</em>
        </h2>
        <div className="requests">
          {requests.map((r) => (
            <button
              className="request"
              key={r.lang}
              onClick={() => start(false, r.say)}
            >
              <span
                className="tongue"
                lang={r.lang === "hi" ? "hi" : undefined}
              >
                {r.name}
              </span>
              <q lang={r.lang}>{r.say}</q>
              <span className="understood">
                {r.rules.map((rule) => (
                  <span key={rule}>{rule}</span>
                ))}
              </span>
              <span className="requestUse">
                Use this request <ArrowRight size={16} />
              </span>
            </button>
          ))}
        </div>
      </div>
      <div className="promises">
        <h2>
          Nothing is ordered <em>until you say so</em>
        </h2>
        <dl>
          {promises.map(([title, text]) => (
            <div key={title}>
              <dt>{title}</dt>
              <dd>{text}</dd>
            </div>
          ))}
        </dl>
      </div>
      <div className="band anywhere">
        <div>
          <h2>Order from your own assistant</h2>
          <p>
            Paste this address into <b className="key">ChatGPT</b>,{" "}
            <b className="key">Claude</b> or another assistant that supports
            MCP, and sign in. You get the same menu, cart and checks.{" "}
            <a href="/developers">How to connect</a>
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
