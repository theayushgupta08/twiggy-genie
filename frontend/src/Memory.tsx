import { useEffect, useState } from "react";
import { toast } from "./toasts";
const blank = {
  cuisine: "",
  restaurant: "",
  avoid: "",
  spice: null as null | number,
};
export function Memory() {
  const [data, setData] = useState(blank),
    [working, setWorking] = useState("GET");
  const busy = !!working;
  async function request(method: string) {
    setWorking(method);
    try {
      const r = await fetch("/api/preferences", {
        method,
        headers: { "X-Twiggy": "web", "Content-Type": "application/json" },
        body: method === "PUT" ? JSON.stringify(data) : undefined,
      });
      if (!r.ok) throw Error();
      setData(await r.json());
      if (method !== "GET")
        toast(
          method === "PUT"
            ? "Saved for your future chats."
            : "Preferences removed.",
          "done",
        );
    } catch {
      toast(
        method === "GET"
          ? "Couldn’t load your taste preferences."
          : "Unable to update preferences. Check your connection.",
      );
    } finally {
      setWorking("");
    }
  }
  useEffect(() => {
    void request("GET");
  }, []);
  return (
    <details className="memory">
      <summary>Taste preferences</summary>
      <p>
        Rank eligible dishes in future chats. Set allergies and diet in Profile.
      </p>
      <form
        onSubmit={(e) => {
          e.preventDefault();
          void request("PUT");
        }}
      >
        <label>
          Favourite cuisine
          <select
            value={data.cuisine}
            onChange={(e) => setData({ ...data, cuisine: e.target.value })}
          >
            {[
              "",
              "South Indian",
              "North Indian",
              "Chinese",
              "Street Food",
              "Biryani",
              "Seafood",
              "Healthy",
              "Desserts",
            ].map((c) => (
              <option key={c} value={c}>
                {c || "Any"}
              </option>
            ))}
          </select>
        </label>
        <label>
          Favourite restaurant
          <input
            value={data.restaurant}
            maxLength={80}
            placeholder="Restaurant name"
            onChange={(e) => setData({ ...data, restaurant: e.target.value })}
          />
        </label>
        <label>
          Disliked dish names
          <input
            value={data.avoid}
            maxLength={150}
            placeholder="Corn, tofu"
            onChange={(e) => setData({ ...data, avoid: e.target.value })}
          />
        </label>
        <label>
          Spice level
          <select
            value={data.spice ?? ""}
            onChange={(e) =>
              setData({
                ...data,
                spice: e.target.value === "" ? null : Number(e.target.value),
              })
            }
          >
            <option value="">Any</option>
            {[0, 1, 2, 3, 4, 5].map((i) => (
              <option key={i}>{i}</option>
            ))}
          </select>
        </label>
        <button disabled={busy} aria-busy={working === "PUT"}>
          Remember preferences
        </button>
        <button
          disabled={busy}
          aria-busy={working === "DELETE"}
          type="button"
          onClick={() => request("DELETE")}
        >
          Forget preferences
        </button>
      </form>
    </details>
  );
}
