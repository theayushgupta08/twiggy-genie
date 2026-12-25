import { useState } from "react";
import type { Profile } from "./Account";
import { MapPin } from "lucide-react";

export type Delivery = {
  profile: Profile | null;
  setProfile: (value: Profile) => void;
};

export function Address({
  delivery,
  resume,
}: {
  delivery: Delivery;
  resume: () => void;
}) {
  const [value, change] = useState("");
  const [saving, save] = useState(false);
  const [error, warn] = useState("");
  const profile = delivery.profile;
  return (
    <form
      className="addressBox"
      onSubmit={async (e) => {
        e.preventDefault();
        if (!value.trim() || saving) return;
        save(true);
        warn("");
        try {
          const response = await fetch("/api/profile/address", {
            method: "PATCH",
            headers: { "X-Twiggy": "web", "Content-Type": "application/json" },
            body: JSON.stringify({ address: value.trim() }),
          });
          if (!response.ok) {
            warn(
              response.status === 401
                ? "Please sign in again."
                : "Couldn’t save this address. Check it and try again.",
            );
            return;
          }
          delivery.setProfile(await response.json());
          resume();
        } catch {
          warn(
            "Couldn’t save the address. Check your connection and try again.",
          );
        } finally {
          save(false);
        }
      }}
    >
      <label>
        <span>
          <MapPin size={16} /> Delivery address · {profile?.city}
        </span>
        <input
          required
          autoComplete="street-address"
          maxLength={500}
          placeholder="Flat, building and street"
          disabled={saving}
          value={value}
          onChange={(e) => change(e.target.value)}
        />
      </label>
      {profile?.kind === "demo" && (
        <p>For this demo, type a fictional address.</p>
      )}
      <button disabled={saving || !value.trim()} aria-busy={saving}>
        {saving ? "Saving" : "Save and review"}
      </button>
      {error && <p role="alert">{error}</p>}
    </form>
  );
}
