import { useEffect, useState } from "react";
import type { Order } from "./Orders";
import "./delivery.css";

export function Delivery({ order }: { order: Order }) {
  const [now, tick] = useState(Date.now);
  useEffect(() => {
    const id = setInterval(() => tick(Date.now()), 1000);
    return () => clearInterval(id);
  }, []);
  const remaining = Math.max(
    0,
    120 - Math.floor((now - Date.parse(order.placed_at)) / 1000),
  );
  const riding = order.status === "OUT_FOR_DELIVERY";
  const fraction = riding ? Math.min(0.98, Math.max(0, 1 - remaining / 30)) : 0;
  const distance = fraction * 349;
  const x =
    34 +
    Math.min(distance, 76) +
    Math.min(147, Math.max(0, distance - 106)) +
    Math.max(0, distance - 283);
  const y =
    71 -
    Math.min(30, Math.max(0, distance - 76)) +
    Math.min(30, Math.max(0, distance - 253));
  return (
    <div className="delivery">
      <svg
        viewBox="0 0 360 104"
        role="img"
        aria-label="Illustrated route to your door"
      >
        <rect width="360" height="104" fill="#fff0cf" rx="16" />
        <path
          d="M0 16H90V68H168V16H225V68H335M36 0V104M135 0V104M244 0V104M315 0V104M0 89H360"
          fill="none"
          stroke="white"
          strokeWidth="9"
        />
        <path
          d="M10 18h14v42H10zM275 4h28v23h-28zM94 27h32v30H94zM190 66h43v14h-43z"
          fill="#ffd98a"
        />
        <path
          d="M34 71H110V41H257V71H323"
          fill="none"
          stroke="#a01b54"
          strokeDasharray="6 5"
          strokeWidth="3"
        />
        <g fill="#2b1220" fontSize="11" fontWeight={700}>
          <text x="14" y="94">
            Kitchen
          </text>
          <text x="299" y="94">
            Home
          </text>
        </g>
        <circle cx="323" cy="71" r="7" fill="#2b1220" />
        <g
          className="courier"
          style={{ transform: "translate(" + x + "px," + y + "px)" }}
        >
          <circle r="13" fill="#a01b54" stroke="white" strokeWidth="2" />
          <g stroke="white" strokeWidth="1.5" fill="none">
            <circle cx="-5" cy="3" r="2.5" />
            <circle cx="6" cy="3" r="2.5" />
            <path d="M-8 1h10l2-6h-4l6 8m-13-7h6v4h-6z" />
          </g>
        </g>
      </svg>
      <p>
        {riding ? "On the way" : "Rider at kitchen"} ·{" "}
        <b className="key">
          {remaining
            ? remaining >= 60
              ? "About " + Math.ceil(remaining / 60) + " min left"
              : "Less than a minute left"
            : "Refreshing"}
          {!remaining && <span className="simmer" aria-hidden="true" />}
        </b>
      </p>
    </div>
  );
}
export function Feedback({ id }: { id: string }) {
  const key = "meal-rating:" + id;
  const [rating, rate] = useState(Number(localStorage.getItem(key)));
  return (
    <div className="rating" aria-label="Your rating">
      <span>{rating ? "Saved on this device" : "Rate your meal"}</span>
      {[1, 2, 3, 4, 5].map((n) => (
        <button
          key={n}
          aria-label={n + " stars"}
          aria-pressed={rating === n}
          onClick={() => {
            localStorage.setItem(key, String(n));
            rate(n);
          }}
        >
          {rating >= n ? "★" : "☆"}
        </button>
      ))}
    </div>
  );
}
