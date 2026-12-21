import { useState, useRef, useEffect } from "react";
import { Heart, X } from "lucide-react";
import type { Dish } from "./menu";
import "./discovery.css";

export function useSaved() {
  const [ids, set] = useState<string[]>(() =>
    JSON.parse(localStorage.getItem("twiggy-favourites") || "[]"),
  );
  function toggle(id: string) {
    const next = ids.includes(id) ? ids.filter((i) => i !== id) : [...ids, id];
    set(next);
    localStorage.setItem("twiggy-favourites", JSON.stringify(next));
  }
  function heart(id: string, name: string) {
    return (
      <button
        className="heart"
        aria-label={"Save " + name}
        aria-pressed={ids.includes(id)}
        onClick={() => toggle(id)}
      >
        <Heart size={17} fill={ids.includes(id) ? "currentColor" : "none"} />
      </button>
    );
  }
  return { ids, heart };
}
type Saved = ReturnType<typeof useSaved>;
export function Restaurants({
  items,
  choose,
  saved,
}: {
  items: Dish[];
  choose: (d: Dish) => void;
  saved: Saved;
}) {
  const restaurants = Array.from(
    new Map(items.map((i) => [i.restaurant_id, i])).values(),
  ).sort(
    (a, b) =>
      Number(saved.ids.includes(b.restaurant_id)) -
        Number(saved.ids.includes(a.restaurant_id)) ||
      Number(b.is_open) - Number(a.is_open) ||
      b.restaurant_rating - a.restaurant_rating,
  );
  return (
    <div className="venues" aria-label="Popular restaurants">
      {restaurants.map((d) => (
        <div key={d.restaurant_id}>
          <button className="venue" onClick={() => choose(d)}>
            <img src={"/food/" + d.photo + ".jpg"} loading="lazy" alt="" />
            <span>
              {d.restaurant}
              <small>
                {d.is_open ? "★ " + d.restaurant_rating.toFixed(1) : "Closed"} ·{" "}
                {d.cuisine}
              </small>
            </span>
          </button>
          {saved.heart(d.restaurant_id, d.restaurant)}
        </div>
      ))}
    </div>
  );
}

export function Details({
  dish,
  close,
  add,
  group,
}: {
  dish: Dish;
  close: () => void;
  add: (quantity: number) => void;
  group: boolean;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [qty, setQty] = useState(1);
  useEffect(() => {
    dialog.current?.showModal();
  }, []);
  return (
    <dialog
      className="detail"
      ref={dialog}
      onClose={close}
      aria-label={dish.name}
    >
      <img src={"/food/" + dish.photo + ".jpg"} alt="" />
      <button className="close" aria-label="Close details" onClick={close}>
        <X size={18} />
      </button>
      <small>{dish.restaurant}</small>
      <h2>{dish.name}</h2>
      <p>
        {dish.diet}
        {dish.jain ? " · Jain" : ""} · Spice {dish.spice}/5 · {dish.eta_minutes}{" "}
        min
      </p>
      <p>
        {dish.allergens.length
          ? "Contains " + dish.allergens.join(", ")
          : "Allergen information unavailable"}
        . Recipe labels are illustrative.
      </p>
      {!group && (
        <label>
          Quantity
          <input
            type="number"
            value={qty || ""}
            min={1}
            max={99}
            onChange={(e) => setQty(Number(e.target.value))}
          />
        </label>
      )}
      <button
        className="primary"
        disabled={
          !dish.is_open || !Number.isInteger(qty) || qty < 1 || qty > 99
        }
        onClick={() => add(qty)}
      >
        {dish.is_open
          ? (group ? "Add to group" : "Add to cart") +
            " · ₹" +
            qty * dish.price_inr
          : "Restaurant closed"}
      </button>
    </dialog>
  );
}
