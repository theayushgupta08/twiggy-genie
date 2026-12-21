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
  return (
    <div className="delivery">
      <svg
        viewBox="0 0 360 104"
        role="img"
        aria-label="Illustrative delivery route, simulated"
      >
        <rect width="360" height="104" fill="#eee8db" rx="16" />
        <path
          d="M0 16H90V68H168V16H225V68H335M36 0V104M135 0V104M244 0V104M315 0V104M0 89H360"
          fill="none"
          stroke="white"
          strokeWidth="9"
        />
        <path
          d="M10 18h14v42H10zM275 4h28v23h-28zM94 27h32v30H94zM190 66h43v14h-43z"
          fill="#c4daba"
        />
        <path
          d="M34 71H110V41H257V71H323"
          fill="none"
          stroke="#a95e37"
          strokeDasharray="6 5"
          strokeWidth="3"
        />
        <g fill="#362039" fontSize="11" fontWeight={700}>
          <text x="14" y="94">
            Kitchen
          </text>
          <text x="299" y="94">
            Home
          </text>
        </g>
        <circle cx="323" cy="71" r="7" fill="#362039" />
        <circle
          className="courier"
          style={{ offsetDistance: fraction * 100 + "%" }}
          r="8"
          stroke="white"
          strokeWidth="3"
          fill="#e95017"
        />
      </svg>
      <p>
        {riding ? "On the way" : "Rider at kitchen"} ·{" "}
        {remaining ? remaining + "s to simulated delivery" : "Refreshing…"}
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
