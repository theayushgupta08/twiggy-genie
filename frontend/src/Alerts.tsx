import { useState, useEffect, useRef } from "react";
import { Bell, BellRing, Download } from "lucide-react";
import type { Order } from "./Orders";
import "./alerts.css";

const supported =
  "serviceWorker" in navigator &&
  "PushManager" in window &&
  "Notification" in window;
const headers = { "X-Twiggy": "web", "Content-Type": "application/json" };
if ("serviceWorker" in navigator)
  navigator.serviceWorker.register("/sw.js").catch(() => {});
const copy: Record<string, string> = {
  ACCEPTED: "Your order was accepted.",
  PREPARING: "Your food is cooking!",
  OUT_FOR_DELIVERY: "Your meal is on the way.",
  DELIVERED: "Your order arrived. Enjoy!",
  CANCELLED: "Your order was cancelled.",
};

type InstallEvent = Event & { prompt: () => Promise<void> };
export function Install() {
  const [prompt, save] = useState<InstallEvent>();
  const [help, toggle] = useState(false);
  useEffect(() => {
    const offer = (e: Event) => {
      e.preventDefault();
      save(e as InstallEvent);
    };
    window.addEventListener("beforeinstallprompt", offer);
    return () => window.removeEventListener("beforeinstallprompt", offer);
  }, []);
  if (matchMedia("(display-mode: standalone)").matches) return null;
  return (
    <div className="install">
      <button
        onClick={() => {
          if (prompt) {
            void prompt.prompt();
            save(undefined);
          } else toggle(!help);
        }}
      >
        <Download size={16} />
        Install Twiggy
      </button>
      {help && (
        <p>
          From your browser menu, choose Install app or Add to Home Screen. On
          iPhone, open Safari and tap Share first.
        </p>
      )}
    </div>
  );
}
async function api(path: string, method: string, body?: unknown) {
  const r = await fetch("/api/push" + path, {
    method,
    headers,
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!r.ok) throw Error();
  return r.json();
}
export function useAlerts(
  signed: boolean,
  session: number,
  watching: boolean,
  rows: Order[],
  open: () => void,
) {
  const [enabled, set] = useState(false);
  const [busy, wait] = useState(false);
  const [note, notice] = useState("");
  const [toast, notify] = useState("");
  const previous = useRef(new Map<string, string>());
  useEffect(() => {
    previous.current.clear();
    set(false);
    notice("");
    notify("");
    if (!signed || !supported || Notification.permission !== "granted") return;
    let current = true;
    api("", "GET")
      .then((r) => {
        if (current) set(r.enabled);
      })
      .catch(() => {});
    return () => {
      current = false;
    };
  }, [session, signed]);
  useEffect(() => {
    if (!signed) return;
    for (const o of rows) {
      const old = previous.current.get(o.order_id);
      if (
        old &&
        old !== o.status &&
        !watching &&
        copy[o.status] &&
        !document.hidden
      )
        notify(copy[o.status]);
      previous.current.set(o.order_id, o.status);
    }
  }, [rows, watching, signed]);
  useEffect(() => {
    if (!toast) return;
    const id = window.setTimeout(() => notify(""), 6500);
    return () => clearTimeout(id);
  }, [toast]);
  useEffect(() => {
    if (!enabled || !signed || !watching) return;
    function mark(visible: boolean) {
      void fetch("/api/push/watching?visible=" + visible, {
        method: "POST",
        headers,
        keepalive: true,
      }).catch(() => {});
    }
    function visibility() {
      mark(!document.hidden);
    }
    visibility();
    const timer = window.setInterval(() => {
      if (!document.hidden) mark(true);
    }, 11000);
    document.addEventListener("visibilitychange", visibility);
    return () => {
      clearInterval(timer);
      document.removeEventListener("visibilitychange", visibility);
      mark(false);
    };
  }, [watching, enabled, signed]);
  async function toggle() {
    if (!supported) {
      notice(
        "Your browser supports updates here in Orders. On iPhone, add Twiggy to your Home Screen for alerts.",
      );
      return;
    }
    wait(true);
    notice("");
    try {
      if (!enabled && (await Notification.requestPermission()) !== "granted") {
        notice(
          "Notifications are off. You can change this in browser settings.",
        );
        return;
      }
      const reg = await navigator.serviceWorker.getRegistration();
      if (!reg?.active) throw Error();
      const existing = await reg.pushManager.getSubscription();
      if (enabled) {
        await api("", "DELETE");
        set(false);
        await existing?.unsubscribe();
        notice("Delivery alerts are off.");
      } else {
        const key = await api("/key", "POST");
        await existing?.unsubscribe();
        const sub = await reg.pushManager.subscribe({
          userVisibleOnly: true,
          applicationServerKey: key.public,
        });
        try {
          await api("", "PUT", sub.toJSON());
        } catch {
          await sub.unsubscribe();
          throw Error();
        }
        set(true);
        notice("You’ll get updates when you leave Orders.");
      }
    } catch {
      notice(
        "Alerts aren’t available right now. Follow your meal here in Orders.",
      );
    } finally {
      wait(false);
    }
  }
  return {
    controls: (
      <div className="alerts">
        <button aria-pressed={enabled} onClick={toggle} disabled={busy}>
          {enabled ? <BellRing size={16} /> : <Bell size={16} />}
          {enabled ? "Turn off delivery alerts" : "Notify me about deliveries"}
        </button>
        {note && <p role="status">{note}</p>}
      </div>
    ),
    toast:
      !watching && signed && toast ? (
        <button
          className="update"
          aria-live="polite"
          onClick={() => {
            notify("");
            open();
          }}
        >
          <Bell size={18} />
          {toast}
        </button>
      ) : null,
  };
}
