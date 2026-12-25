import { explain } from "./feedback";
import { useEffect, useRef, useState } from "react";
import { toast } from "./toasts";

const headers = { "X-Twiggy": "web", "Content-Type": "application/json" };
export function Group({
  refresh,
  setSharing,
}: {
  refresh: () => void;
  setSharing: (v: boolean) => void;
}) {
  const [link, setLink] = useState("");
  useEffect(() => {
    if (!link) return;
    setSharing(true);
    const timer = setTimeout(() => {
      setLink("");
      toast("Invite expired.", "info");
    }, 3600000);
    return () => {
      clearTimeout(timer);
      setSharing(false);
    };
  }, [link, setSharing]);
  async function change(method: string) {
    try {
      const res = await fetch("/api/groups", { method, headers });
      if (!res.ok) throw Error();
      setLink(
        method === "POST"
          ? location.origin + "/#group=" + (await res.json()).invite
          : "",
      );
      toast(method === "POST" ? "Invite ready." : "Sharing stopped.", "done");
    } catch {
      toast("Could not update sharing. Please sign in and try again.");
    }
  }
  return (
    <details>
      <summary>Group order</summary>
      <button onClick={() => change("POST")}>Create new invite</button>
      {link && (
        <p>
          Copy this one-hour link. Signed-in friends can add dishes. This cart
          refreshes automatically.
        </p>
      )}
      {link && (
        <input
          aria-label="Invite link"
          readOnly
          value={link}
          onFocus={(e) => e.target.select()}
          style={{ width: "100%" }}
        />
      )}
      {link && (
        <button
          onClick={() =>
            navigator.clipboard
              .writeText(link)
              .then(() =>
                toast(
                  "Link copied. Keep this tab open for live updates.",
                  "done",
                ),
              )
              .catch(() => toast("Select and copy the link above.", "info"))
          }
        >
          Copy invite
        </button>
      )}
      {link && <Room key={link} code={link.split("#group=")[1]} host />}
      <button onClick={refresh}>Refresh shared cart</button>
      <button onClick={() => change("DELETE")}>Stop sharing</button>
    </details>
  );
}

export const invite = new URLSearchParams(location.hash.slice(1)).get("group");
export async function contribute(item_id: string) {
  try {
    const res = await fetch("/api/groups/items", {
      method: "POST",
      headers,
      body: JSON.stringify({ item_id, invite }),
    });
    if (res.ok) {
      window.dispatchEvent(new Event("twiggy:guest"));
      return { ok: true, text: "Added to the host’s cart." };
    }
    if (res.status === 401)
      return { ok: false, text: "Sign in or use a demo account first." };
    return {
      ok: false,
      text: explain(
        res.status,
        (await res.json()).detail,
        "Check your invite, preferences and restaurant before trying again.",
      ),
    };
  } catch {
    return {
      ok: false,
      text: "Connection lost. Check with your host before trying again.",
    };
  }
}

type Person = { name: string; ready: boolean; items: number; total: number };
export function Room({ code, host = false }: { code: string; host?: boolean }) {
  const [people, set] = useState<Person[]>([]);
  // The room refreshes every few seconds. Report an outage once, not each time.
  const lost = useRef(false);
  const [busy, wait] = useState(false);
  const [closed, close] = useState(false);
  useEffect(() => {
    const c = new AbortController();
    async function load() {
      if (document.hidden) return;
      try {
        const r = await fetch("/api/groups/room", {
          method: "POST",
          headers,
          signal: c.signal,
          body: JSON.stringify({ invite: code }),
        });
        if (r.status === 404) {
          close(true);
          return;
        }
        if (!r.ok) throw Error();
        const data = await r.json();
        if (!c.signal.aborted) {
          set(host ? data.members : [data]);
          lost.current = false;
        }
      } catch {
        if (c.signal.aborted || lost.current) return;
        lost.current = true;
        toast("Can’t refresh the group right now.");
      }
    }
    if (closed || busy) return;
    void load();
    const timer = host ? window.setInterval(load, 9000) : undefined;
    window.addEventListener("twiggy:guest", load);
    return () => {
      window.clearInterval(timer);
      c.abort();
      window.removeEventListener("twiggy:guest", load);
    };
  }, [host, code, busy, closed]);
  async function ready() {
    wait(true);
    try {
      const r = await fetch("/api/groups/room", {
        method: "POST",
        headers,
        body: JSON.stringify({ invite: code, ready: !people[0].ready }),
      });
      if (!r.ok) throw Error();
      set([await r.json()]);
    } catch {
      toast("Couldn’t update your status. Try again.");
    } finally {
      wait(false);
    }
  }
  if (closed) return <p>This invitation has ended.</p>;
  return (
    <div className="circleRoom">
      <b>{host ? "Around the table" : "Your group picks"}</b>
      {people.map((p, i) => (
        <div key={i}>
          <span>
            {host ? p.name : "You"} · {p.items} added · ₹{p.total}
          </span>
          <b>{p.ready ? "✓ Ready" : "Choosing"}</b>
        </div>
      ))}
      {!people.length && host && <p>Waiting for your friends…</p>}
      {!host && people.length > 0 && (
        <button disabled={busy} onClick={ready}>
          {people[0].ready ? "Keep choosing" : "I’m done"}
        </button>
      )}
      <small>What each guest added. The host can still edit the cart.</small>
    </div>
  );
}
