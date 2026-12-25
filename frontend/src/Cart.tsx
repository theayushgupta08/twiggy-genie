import { Address, type Delivery } from "./Address";
import { Notice, explain, friendly } from "./feedback";
import { ShoppingBag, Trash2, X } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import type { Dish } from "./menu";

export type Basket = {
  revision: number;
  items: { dish: Dish; quantity: number; subtotal_inr: number }[];
  total_inr: number;
  budget_inr: number;
  max_total_inr: number | null;
  over_budget: boolean;
  eta_minutes: number | null;
  issues: string[];
};

type Review = {
  cart: Basket;
  confirmation_id: string;
  expires_at: string;
  required_approval: "above_budget" | "high_value" | null;
};

export function useBasket(
  session: number,
  showOrders: () => void,
  delivery: Delivery,
) {
  const [basket, setBasket] = useState<Basket>();
  const [addressNeeded, requireAddress] = useState(false);
  const [review, setReview] = useState<Review>();
  useEffect(() => {
    if (!review) return;
    const timer = window.setTimeout(
      () => {
        setReview(undefined);
        setError("Review expired. Preview the cart again.");
      },
      Math.max(0, Date.parse(review.expires_at) - Date.now()),
    );
    return () => window.clearTimeout(timer);
  }, [review]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const dialog = useRef<HTMLDialogElement>(null);
  const pending = useRef<AbortController | null>(null);
  const [removed, undo] = useState<{
    line: Basket["items"][number];
    cap: number | null;
  }>();
  const [other, switching] = useState<{ dish: Dish; quantity: number }>();
  async function request(
    method = "GET",
    item?: string,
    quantity?: number,
    cap?: number | null,
  ) {
    switching(undefined);
    undo(undefined);
    setReview(undefined);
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
        headers: {
          "X-Twiggy": "web",
          "Content-Type": "application/json",
          ...(method === "GET"
            ? {}
            : { "Idempotency-Key": crypto.randomUUID() }),
        },
        body:
          method === "POST"
            ? JSON.stringify({
                item_id: item,
                quantity: quantity ?? 1,
                max_total_inr: cap,
              })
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
        setError(
          explain(res.status, data.detail, "Could not update your cart."),
        );
      else {
        const line = basket?.items.find((i) => i.dish.id === item);
        if (method === "DELETE" && line)
          undo({ line, cap: basket?.max_total_inr ?? null });
        setBasket(data);
        return true;
      }
    } catch {
      if (!controller.signal.aborted)
        setError("Cart unavailable. Please try again.");
    } finally {
      if (!controller.signal.aborted) setBusy(false);
    }
  }
  useEffect(() => {
    requireAddress(false);
    setBasket(undefined);
    void request();
    return () => pending.current?.abort();
  }, [session]);
  const [sharing, setSharing] = useState(false);
  useEffect(() => {
    setSharing(false);
  }, [session]);
  useEffect(() => {
    if (!sharing || busy || !basket) return;
    const controller = new AbortController();
    let timer: number;
    async function sync() {
      try {
        if (document.visibilityState === "visible") {
          const r = await fetch("/api/cart", { signal: controller.signal });
          if (r.ok) {
            const next: Basket = await r.json();
            if (
              !controller.signal.aborted &&
              next.revision !== basket?.revision
            ) {
              setBasket(next);
              setReview(undefined);
              if (review)
                setError("Shared cart changed. Preview the new total.");
            }
          } else if (r.status === 401) setSharing(false);
        }
      } catch {
        /* A transient outage must not overwrite a cart. */
      } finally {
        if (!controller.signal.aborted) timer = window.setTimeout(sync, 6000);
      }
    }
    timer = window.setTimeout(sync, 3500);
    return () => {
      controller.abort();
      window.clearTimeout(timer);
    };
  }, [sharing, busy, basket, review]);
  async function reviewCart() {
    const controller = new AbortController();
    pending.current = controller;
    setBusy(true);
    setError("");
    try {
      const res = await fetch(
        "/api/checkout/" + (review ? "approve" : "preview"),
        {
          method: "POST",
          signal: controller.signal,
          headers: { "X-Twiggy": "web", "Content-Type": "application/json" },
          body: review
            ? JSON.stringify({
                confirmation_id: review.confirmation_id,
                approve: review.required_approval,
              })
            : undefined,
        },
      );
      const data = await res.json();
      if (controller.signal.aborted) return;
      if (!res.ok && data.detail === "Delivery address required.") {
        requireAddress(true);
        setReview(undefined);
        return;
      }
      if (!res.ok)
        throw new Notice(
          explain(res.status, data.detail, "Please check your cart again."),
        );
      setReview(data);
      setBasket(data.cart);
    } catch (err) {
      if (!controller.signal.aborted) {
        setReview(undefined);
        setError(friendly(err, "Please review your cart again."));
      }
    } finally {
      if (!controller.signal.aborted) setBusy(false);
    }
  }
  async function place() {
    if (!review || review.required_approval || busy) return;
    setBusy(true);
    setError("");
    try {
      const r = await fetch("/api/orders", {
        method: "POST",
        headers: { "X-Twiggy": "web", "Content-Type": "application/json" },
        body: JSON.stringify({ confirmation_id: review.confirmation_id }),
      });
      if (!r.ok) {
        if (r.status >= 500) throw new Error();
        setError(explain(r.status, null, "Please review your cart again."));
        return;
      }
      setBasket(undefined);
      dialog.current?.close();
      showOrders();
    } catch {
      dialog.current?.close();
      void request();
      showOrders();
      setError("Check Orders before retrying. We lost the connection.");
    } finally {
      setReview(undefined);
      setBusy(false);
    }
  }
  function open(item?: string, quantity = 1, dish?: Dish) {
    dialog.current?.showModal();
    if (
      dish &&
      basket?.items.length &&
      dish.restaurant_id !== basket.items[0].dish.restaurant_id
    ) {
      switching({ dish, quantity });
      setReview(undefined);
      undo(undefined);
      setError("");
      return;
    }
    void request(item ? "POST" : "GET", item, quantity);
  }
  const count = basket?.items.reduce((n, i) => n + i.quantity, 0) ?? 0;
  const panel = (
    <dialog
      className="basket"
      ref={dialog}
      aria-label="Your cart"
      onClose={() => setReview(undefined)}
    >
      <button
        className="close"
        aria-label="Close cart"
        onClick={() => dialog.current?.close()}
      >
        <X size={20} />
      </button>
      <small>TWIGGY GENIE</small>
      <h2>Your cart</h2>
      {other && (
        <div className="receipt">
          <b>Switch to {other.dish.restaurant}?</b>
          <p>
            One order can only come from one restaurant. Your cart is from{" "}
            {basket?.items[0]?.dish.restaurant}. Switching removes those items
            and adds {other.dish.name}.
          </p>
          <button onClick={() => switching(undefined)}>Keep my cart</button>
          <button
            disabled={busy}
            onClick={async () => {
              const { dish, quantity } = other;
              if (await request("DELETE"))
                await request("POST", dish.id, quantity);
            }}
          >
            Switch restaurant
          </button>
        </div>
      )}
      {removed && (
        <div className="receipt" role="status">
          Removed {removed.line.dish.name}
          <button
            onClick={() =>
              request(
                "POST",
                removed.line.dish.id,
                removed.line.quantity,
                removed.cap,
              )
            }
          >
            Undo
          </button>
        </div>
      )}
      {error && <p role="alert">{error}</p>}
      {error.endsWith("in Profile.") && (
        <button
          className="primary"
          onClick={() => {
            dialog.current?.close();
            window.dispatchEvent(new Event("twiggy:account"));
          }}
        >
          Edit profile
        </button>
      )}
      {busy && (
        <p role="status">
          Updating
          <span className="simmer" aria-hidden="true" />
        </p>
      )}
      {!busy && !error && !count && (
        <p>Your cart is empty. Add a dish from the menu.</p>
      )}
      {basket && count > 0 && (
        <>
          <h3>{basket.items[0].dish.restaurant}</h3>
          {basket.items.map(({ dish, quantity, subtotal_inr }) => (
            <div className="cartLine" key={dish.id}>
              <img
                className="bite"
                alt=""
                src={"/food/" + dish.photo + ".jpg"}
              />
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
            <p
              role="alert"
              key={explain(
                409,
                issue,
                "Check your cart and delivery preferences.",
              )}
            >
              {explain(409, issue, "Check your cart and delivery preferences.")}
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
          {basket.max_total_inr !== null && (
            <p>Cart limit ₹{basket.max_total_inr}</p>
          )}
          {!other && !basket.issues.length && (
            <div className="reviewBox">
              {!delivery.profile?.address || addressNeeded ? (
                <Address
                  delivery={delivery}
                  resume={() => {
                    requireAddress(false);
                    void reviewCart();
                  }}
                />
              ) : !review ? (
                <button disabled={busy} aria-busy={busy} onClick={reviewCart}>
                  Preview order
                </button>
              ) : (
                <>
                  <small>ORDER PREVIEW</small>
                  <p>
                    Deliver to{" "}
                    <b className="key">
                      {delivery.profile.address} · {delivery.profile.city}
                    </b>
                  </p>
                  {review.required_approval === "above_budget" && (
                    <>
                      <p>
                        Your usual budget is ₹{basket.budget_inr}. Allow ₹
                        {basket.total_inr} for this cart?
                      </p>
                      <button
                        disabled={busy}
                        aria-busy={busy}
                        onClick={reviewCart}
                      >
                        Approve budget exception
                      </button>
                    </>
                  )}
                  {review.required_approval === "high_value" && (
                    <>
                      <p>
                        This total exceeds ₹2,000. Confirm the full amount
                        separately.
                      </p>
                      <button
                        disabled={busy}
                        aria-busy={busy}
                        onClick={reviewCart}
                      >
                        Confirm ₹{basket.total_inr} total
                      </button>
                    </>
                  )}
                  {!review.required_approval && (
                    <>
                      <p>
                        Demo in {basket.items[0].dish.city}. No payment or real
                        delivery.
                      </p>
                      <button disabled={busy} aria-busy={busy} onClick={place}>
                        Place order · ₹{basket.total_inr}
                      </button>
                    </>
                  )}
                  <p>
                    Review expires at{" "}
                    {new Date(review.expires_at).toLocaleTimeString()}
                  </p>
                </>
              )}
            </div>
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
    basket,
    delivery,
    busy,
    setSharing,
    refresh: () => request(),
    change: (item: string, quantity: number) =>
      quantity < 1 ? request("DELETE", item) : request("PATCH", item, quantity),
    open,
    panel,
    button: (
      <button
        key={count}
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
