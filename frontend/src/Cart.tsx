import { ShoppingBag, Trash2, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import type { Dish } from "./menu";

type Basket = {
  items: { dish: Dish; quantity: number; subtotal_inr: number }[];
  total_inr: number;
  budget_inr: number;
  over_budget: boolean;
  eta_minutes: number | null;
  issues: string[];
};

export function useBasket(session: number) {
  const [basket, setBasket] = useState<Basket>();
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const dialog = useRef<HTMLDialogElement>(null);
  const pending = useRef<AbortController | null>(null);
  async function request(method = "GET", item?: string, quantity?: number) {
    pending.current?.abort();
    const controller = new AbortController();
    pending.current = controller;
    setError("");
    setBusy(true);
    const path =
      method === "POST"
        ? "/items"
        : item
          ? "/items/" + encodeURIComponent(item)
          : "";
    try {
      const res = await fetch("/api/cart" + path, {
        method,
        signal: controller.signal,
        headers: { "X-Twiggy": "web", "Content-Type": "application/json" },
        body:
          method === "POST"
            ? JSON.stringify({ item_id: item })
            : method === "PATCH"
              ? JSON.stringify({ quantity })
              : undefined,
      });
      const data = await res.json();
      if (controller.signal.aborted) return;
      if (res.status === 401) {
        setBasket(undefined);
        if (method !== "GET")
          setError("Sign in or try a demo account to add dishes.");
      } else if (!res.ok)
        setError(data.detail || "Could not update your cart.");
      else setBasket(data);
    } catch {
      if (!controller.signal.aborted)
        setError("Cart unavailable. Please try again.");
    } finally {
      if (!controller.signal.aborted) setBusy(false);
    }
  }
  useEffect(() => {
    setBasket(undefined);
    void request();
    return () => pending.current?.abort();
  }, [session]);
  function open(item?: string) {
    dialog.current?.showModal();
    void request(item ? "POST" : "GET", item);
  }
  const count = basket?.items.reduce((n, i) => n + i.quantity, 0) ?? 0;
  const panel = (
    <dialog className="basket" ref={dialog} aria-label="Your cart">
      <button
        className="close"
        aria-label="Close cart"
        onClick={() => dialog.current?.close()}
      >
        <X size={20} />
      </button>
      <small>TWIGGY GENIE</small>
      <h2>Your cart</h2>
      {error && <p role="alert">{error}</p>}
      {busy && <p role="status">Updating…</p>}
      {!busy && !error && !count && (
        <p>Your cart is empty. Add a dish from the menu.</p>
      )}
      {basket && count > 0 && (
        <>
          <h3>{basket.items[0].dish.restaurant}</h3>
          {basket.items.map(({ dish, quantity, subtotal_inr }) => (
            <div className="cartLine" key={dish.id}>
              <h4>
                {dish.name}
                <span>₹{subtotal_inr}</span>
              </h4>
              <div>
                <button
                  aria-label={"Decrease " + dish.name}
                  disabled={busy || quantity === 1}
                  onClick={() => request("PATCH", dish.id, quantity - 1)}
                >
                  −
                </button>
                {quantity}
                <button
                  aria-label={"Increase " + dish.name}
                  disabled={busy || quantity === 99}
                  onClick={() => request("PATCH", dish.id, quantity + 1)}
                >
                  +
                </button>
                <button
                  aria-label={"Remove " + dish.name}
                  disabled={busy}
                  onClick={() => request("DELETE", dish.id)}
                >
                  <Trash2 size={16} />
                </button>
              </div>
            </div>
          ))}
          {basket.issues.map((issue) => (
            <p role="alert" key={issue}>
              {issue}
            </p>
          ))}
          <h2>
            Total <span>₹{basket.total_inr}</span>
          </h2>
          {basket.eta_minutes && (
            <p>About {basket.eta_minutes} min to the city centre</p>
          )}
          {basket.over_budget && (
            <p role="alert">
              ₹{basket.total_inr - basket.budget_inr} above your saved budget
            </p>
          )}
          <button
            className="switch"
            disabled={busy}
            onClick={() => request("DELETE")}
          >
            Clear cart
          </button>
        </>
      )}
      <button className="primary" onClick={() => dialog.current?.close()}>
        Continue browsing
      </button>
    </dialog>
  );
  return {
    busy,
    open,
    panel,
    button: (
      <button
        className="basketButton"
        aria-label={"Cart, " + count + " items"}
        disabled={busy}
        onClick={() => open()}
      >
        <ShoppingBag size={17} />
        {count}
      </button>
    ),
  };
}
