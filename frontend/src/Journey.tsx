import {
  Check,
  ReceiptText,
  Store,
  CookingPot,
  Bike,
  House,
} from "lucide-react";
import type { Order } from "./Orders";
import { Delivery } from "./Delivery";
import "./journey.css";

export const labels = [
  "Placed",
  "Accepted",
  "Preparing",
  "On the way",
  "Delivered",
];
const scenes = [
  "Your order is in!",
  "The kitchen said yes!",
  "Your meal is cooking",
  "Your rider is on the way",
  "Enjoy your meal!",
];
const icons = [ReceiptText, Store, CookingPot, Bike, House];

function Scene({ index }: { index: number }) {
  return (
    <svg
      className="scene"
      viewBox="0 0 220 122"
      aria-hidden="true"
      fill="none"
      stroke="#452039"
      strokeWidth="3.4"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      <ellipse
        cx="110"
        cy="109"
        rx="70"
        ry="5"
        fill="#df9477"
        opacity=".29"
        stroke="none"
      />
      <g stroke="#fc773b" className="glint">
        <path d="M28 47v13m-7-6h14m147-30v10m-5-5h10M44 30l-4-5m125 59 6 4" />
      </g>
      {index === 0 && (
        <>
          <rect x="64" y="62" width="92" height="42" rx="10" fill="#ff7032" />
          <path d="M73 75h74" />
          <g className="ticket">
            <path
              d="M81 75V16l8 5 9-5 10 5 10-5 11 5 10-5v59Z"
              fill="#fffaf1"
            />
            <path d="M93 36h33M93 46h24M93 60h13m15 0h6" />
          </g>
        </>
      )}
      {index === 1 && (
        <>
          <rect x="61" y="35" width="98" height="70" rx="4" fill="#ffbf6b" />
          <path d="M75 105V65h28v40M118 64h29v25h-29Z" fill="#fff4cf" />
          <path
            d="M53 40 67 16h86l14 24q-1 20-23 10-11 9-22 0-12 9-23 0-13 8-24 0-20 9-22-10Z"
            fill="#ff7032"
          />
          <path
            d="m85 18-6 22m31-22v22m24-22 7 22"
            stroke="#fff3db"
            strokeWidth="10"
          />
          <g className="seal">
            <circle cx="144" cy="79" r="24" fill="#2d8063" />
            <path d="m133 78 8 9 15-17" stroke="white" strokeWidth="5" />
          </g>
        </>
      )}
      {index === 2 && (
        <>
          <g className="mist" stroke="#ed763a">
            <path d="M82 46q9-9 0-16t0-17M105 41q10-7 0-16t0-15M127 45q8-8 0-15t0-14" />
          </g>
          <path d="M57 103h103M66 90h80v13H66Z" fill="#813e43" />
          <g className="toss">
            <path d="M57 64q4 26 22 26h48q16-1 22-26Z" fill="#ff6329" />
            <path d="m149 67 39-18q7-2 3-9t-10-3l-33 22" fill="#542939" />
            <path d="M56 63h94" strokeWidth="6" />
          </g>
          <g className="foodFlip">
            <path d="M70 53q3-14 15-5l-4 10Z" fill="#4cb68c" />
            <circle cx="100" cy="50" r="7" fill="#ffa82e" />
            <path d="m120 46 9 6-10 8-6-5Z" fill="#f86b45" />
          </g>
        </>
      )}
      {index === 3 && (
        <>
          <path
            className="road"
            d="M17 103h186M8 72h29M21 62h26M5 84h19"
            strokeDasharray="22 11"
          />
          <g className="ride">
            <g fill="#fffaf2" strokeWidth="7">
              <circle cx="78" cy="88" r="14" />
              <circle cx="159" cy="88" r="14" />
            </g>
            <path
              d="M50 83q0-28 32-26l25 21h21l12-32h10l11 24q-16 0-20 17H59Z"
              fill="#ff6829"
            />
            <rect x="49" y="30" width="37" height="29" rx="6" fill="#ffae46" />
            <path
              d="M94 61q-3-23 12-28t21 14l16-2m-36 14 12 2 3 13"
              fill="#5fb79a"
              strokeWidth="7"
            />
            <circle cx="117" cy="23" r="14" fill="#ffddb1" />
            <path d="M101 24q-1-16 15-17t18 15Z" fill="#ff6729" />
            <circle cx="124" cy="29" r="1" fill="#452039" />
          </g>
        </>
      )}
      {index === 4 && (
        <>
          <path d="M65 54v51h90V54l-45-38Z" fill="#fff0c6" />
          <path d="m54 61 56-47 56 47" stroke="#fc632b" strokeWidth="10" />
          <path d="M94 104V59h32v45" fill="#633645" />
          <path d="M136 75h33l4 30h-40Z" fill="#ffa42b" />
          <path d="M145 77q0-18 14 0" />
          {Array.from({ length: 16 }, (_, i) => (
            <path
              className="confetti"
              key={i}
              style={{ animationDelay: i * 0.09 + "s" }}
              stroke={["#ef4123", "#329d74", "#ed9c25"][i % 3]}
              d={`M${i * 13 + 8} ${(i * 17) % 37}l4 6`}
            />
          ))}
        </>
      )}
    </svg>
  );
}
export function Journey({ order, index }: { order: Order; index: number }) {
  return (
    <div className="journey">
      <div className="story" key={index}>
        <Scene index={index} />
        <h4 role="status">{scenes[index]}</h4>
      </div>
      <ol aria-label="Order progress" className="rail">
        <li aria-hidden="true" className="bar">
          <div style={{ width: index * 25 + "%" }} />
        </li>
        {icons.map((Icon, i) => (
          <li
            key={labels[i]}
            className={i < index ? "complete" : ""}
            aria-current={index === i ? "step" : undefined}
          >
            <span>{i < index ? <Check size={17} /> : <Icon size={18} />}</span>
            {labels[i]}
          </li>
        ))}
      </ol>
      {index < 4 && <Delivery order={order} />}
    </div>
  );
}
