import { explain } from "./feedback";
import { useEffect, useState } from "react";

const headers = { "X-Twiggy": "web", "Content-Type": "application/json" };
export function Group({
  refresh,
  setSharing,
}: {
  refresh: () => void;
  setSharing: (v: boolean) => void;
}) {
  const [link, setLink] = useState(""),
    [notice, setNotice] = useState("");
  useEffect(() => {
    if (!link) return;
    setSharing(true);
    const timer = setTimeout(() => {
      setLink("");
      setNotice("Invite expired.");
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
      setNotice(
        method === "POST"
          ? "Copy this one-hour link. Signed-in friends can add dishes. This cart refreshes automatically."
          : "Sharing stopped.",
      );
    } catch {
      setNotice("Could not update sharing. Please sign in and try again.");
    }
  }
  return (
    <details>
      <summary>Group order</summary>
      <button onClick={() => change("POST")}>Create new invite</button>
      <p role="status">{notice}</p>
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
                setNotice("Link copied. Keep this tab open for live updates."),
              )
              .catch(() => setNotice("Select and copy the link above."))
          }
        >
          Copy invite
        </button>
      )}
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
    if (res.ok) return "Added to the host’s cart.";
    if (res.status === 401) return "Sign in or use a demo account first.";
    return explain(
      res.status,
      (await res.json()).detail,
      "Check your invite, preferences and restaurant before trying again.",
    );
  } catch {
    return "Connection lost. Check with your host before trying again.";
  }
}
