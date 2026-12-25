import { toast } from "./toasts";
import { useAlerts } from "./Alerts";
import { explain } from "./feedback";
import { useEffect, useState, useRef } from "react";
import { Journey, labels } from "./Journey";
import { Feedback } from "./Delivery";
import { ReceiptText, X } from "lucide-react";
import type { Basket } from "./Cart";
import { Loader } from "./Loader";
export type Order = {
  order_id: string;
  status: string;
  placed_at: string;
  cart: Basket;
};
export const stages = [
  "PLACED",
  "ACCEPTED",
  "PREPARING",
  "OUT_FOR_DELIVERY",
  "DELIVERED",
];
export function useOrders(
  signed: boolean,
  session: number,
  showCart: () => void,
) {
  const ref = useRef<HTMLDialogElement>(null);
  const [rows, setRows] = useState<Order[]>([]);
  const [loaded, setLoaded] = useState(false);
  const [active, setActive] = useState(false);
  const [failed, fail] = useState(false);
  const [confirm, setConfirm] = useState("");
  const [version, setVersion] = useState(0);
  useEffect(() => {
    setRows([]);
    setLoaded(false);
    setActive(false);
    ref.current?.close();
  }, [session]);
  useEffect(() => {
    const changed = () => {
      // The list is out of date until the new order arrives.
      setLoaded(false);
      setVersion((v) => v + 1);
    };
    window.addEventListener("twiggy:placed", changed);
    return () => window.removeEventListener("twiggy:placed", changed);
  }, []);
  useEffect(() => {
    if (!signed) return;
    const c = new AbortController();
    let timer: number;
    async function load() {
      try {
        const r = await fetch("/api/orders", { signal: c.signal });
        if (!r.ok) {
          setRows([]);
          fail(true);
          toast(
            r.status === 401
              ? "Sign in to see your orders."
              : "Could not load orders.",
          );
          return;
        }
        const data = await r.json();
        if (!c.signal.aborted) {
          const sorted: Order[] = data.orders;
          sorted.sort((a, b) => Number(live(b)) - Number(live(a)));
          setRows(sorted);
          setLoaded(true);
          fail(false);
          if (
            data.orders.some((o: Order) =>
              stages.slice(0, 4).includes(o.status),
            )
          )
            timer = window.setTimeout(load, active ? 4000 : 8500);
        }
      } catch {
        if (c.signal.aborted) return;
        fail(true);
        toast("Connection lost. Your orders didn’t refresh.");
      }
    }
    void load();
    return () => {
      c.abort();
      clearTimeout(timer);
    };
  }, [signed, session, active, version]);
  function live(o: Order) {
    return stages.slice(0, 4).includes(o.status);
  }
  const activeRows = rows.filter(live);

  function open() {
    setConfirm("");
    setActive(true);
    ref.current?.showModal();
  }
  const alerts = useAlerts(signed, session, active, rows, open);
  const deepLink = new URLSearchParams(location.search).get("order");
  useEffect(() => {
    if (active && deepLink && rows.length)
      ref.current
        ?.querySelectorAll(".receipt")
        [rows.findIndex((o) => o.order_id === deepLink)]?.scrollIntoView({
          block: "start",
        });
  }, [active, deepLink, rows.length]);
  const [rebuilding, setRebuilding] = useState(false);
  async function reorder(id: string) {
    setRebuilding(true);
    try {
      const r = await fetch("/api/orders/" + id + "/reorder", {
        method: "POST",
        headers: { "X-Twiggy": "web" },
      });
      if (!r.ok) {
        toast(
          explain(
            r.status,
            null,
            "Check that your cart is empty and the dishes are available.",
          ),
        );
        return;
      }
      ref.current?.close();
      showCart();
    } catch {
      toast("Check the cart before retrying.");
    } finally {
      setRebuilding(false);
    }
  }
  async function cancel(id: string) {
    if (confirm !== id) {
      setConfirm(id);
      return;
    }
    setConfirm("");
    try {
      const r = await fetch("/api/orders/" + id + "/cancel", {
        method: "POST",
        headers: { "X-Twiggy": "web" },
      });
      if (r.ok) toast("Order cancelled.", "done");
      else
        toast(
          explain(
            r.status,
            null,
            "We couldn’t cancel this order. Check its latest status.",
          ),
        );
      setVersion((v) => v + 1);
    } catch {
      toast("Could not cancel. Check status before retrying.");
    }
  }
  return {
    open,
    active,
    rows,
    pill:
      !active && signed && activeRows.length > 0 ? (
        <button className="trackPill" onClick={open}>
          <ReceiptText size={16} />
          {activeRows.length > 1
            ? activeRows.length + " active orders"
            : labels[stages.indexOf(activeRows[0].status)]}{" "}
          · Track →
        </button>
      ) : null,
    button: (
      <button className="ordersButton" aria-label="Orders" onClick={open}>
        <ReceiptText size={18} />
        <span>Orders</span>
      </button>
    ),
    panel: (
      <dialog
        ref={ref}
        aria-label="Order history"
        className="history"
        onClose={() => setActive(false)}
      >
        <button
          className="close"
          aria-label="Close orders"
          onClick={() => ref.current?.close()}
        >
          <X />
        </button>
        <small>TWIGGY GENIE</small>
        <h2>Your orders</h2>
        {alerts.controls}
        {failed && !rows.length && (
          <p>
            Your orders didn’t load.{" "}
            <button
              onClick={() => {
                fail(false);
                setVersion((v) => v + 1);
              }}
            >
              Try again
            </button>
          </p>
        )}
        {!rows.length &&
          !failed &&
          (loaded ? (
            <p role="status">No recent orders.</p>
          ) : (
            <Loader label="Loading your orders" />
          ))}
        {rows.map((o) => (
          <div className="receipt" key={o.order_id}>
            {o === rows[activeRows.length] && <small>PAST ORDERS</small>}
            <p>
              {new Date(o.placed_at).toLocaleString("en-IN", {
                month: "short",
                day: "numeric",
                hour: "numeric",
                minute: "2-digit",
              })}
            </p>
            <h3>
              {o.cart.items[0].dish.restaurant} · ₹{o.cart.total_inr}
            </h3>
            {o.cart.items.map((i) => (
              <p key={i.dish.id}>
                {i.quantity} × {i.dish.name}
              </p>
            ))}
            {active &&
            (live(o) ||
              (o.status === "DELIVERED" &&
                Date.now() - Date.parse(o.placed_at) < 210000)) ? (
              <Journey order={o} index={stages.indexOf(o.status)} />
            ) : (
              <p>{o.status === "CANCELLED" ? "Cancelled" : "Delivered"}</p>
            )}
            {o.status === "DELIVERED" && <Feedback id={o.order_id} />}
            {!live(o) && (
              <button disabled={rebuilding} onClick={() => reorder(o.order_id)}>
                Reorder to cart
              </button>
            )}
            {stages.slice(0, 2).includes(o.status) && (
              <button onClick={() => cancel(o.order_id)}>
                {confirm === o.order_id
                  ? "Confirm cancellation"
                  : "Cancel order"}
              </button>
            )}
          </div>
        ))}
      </dialog>
    ),
  };
}
