import { useEffect, useRef, useState, type FormEvent } from "react";
import { UserRound, X } from "lucide-react";

type Profile = {
  kind: "demo" | "member" | "eval";
  city: string;
  address: string;
  budget: number;
  diet: string;
  allergens: string[];
};
type Props = { cities: string[]; selectCity: (city: string) => void };

async function api(path: string, method = "GET", data?: unknown) {
  const response = await fetch("/api/" + path, {
    method,
    headers: { "Content-Type": "application/json", "X-Twiggy": "web" },
    body: JSON.stringify(data),
  });
  if (response.status === 401 && method === "GET") return null;
  const value = await response.json();
  if (!response.ok) throw Error(value.detail || "Unable to complete request");
  return value;
}

export function Account({ cities, selectCity }: Props) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [profile, setProfile] = useState<Profile | null>(null);
  const [signup, setSignup] = useState(false);
  const [busy, setBusy] = useState(true);
  const [notice, setNotice] = useState("");
  function apply(p: Profile | null) {
    setProfile(p);
    if (p) selectCity(p.city);
  }
  useEffect(() => {
    api("profile")
      .then(apply)
      .catch(() => setNotice("Unable to load profile"))
      .finally(() => setBusy(false));
  }, []);
  async function run(work: () => Promise<void>) {
    setBusy(true);
    setNotice("");
    try {
      await work();
    } catch (error) {
      setNotice(error instanceof Error ? error.message : "Please try again");
    } finally {
      setBusy(false);
    }
  }
  function authenticate(action: string, credentials?: unknown) {
    return run(async () => {
      const result = await api("auth/" + action, "POST", credentials);
      if (result.status === "confirm_email") {
        setSignup(false);
        setNotice("Confirm your email, then sign in.");
        return;
      }
      const account = await api("profile");
      if (!account)
        throw Error("Session unavailable. Check your cookie settings.");
      apply(account);
      if (action !== "signup") dialog.current?.close();
    });
  }
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    if (!profile)
      return authenticate(
        signup ? "signup" : "login",
        Object.fromEntries(form),
      );
    const data = {
      ...Object.fromEntries(form),
      budget: Number(form.get("budget")),
      allergens: String(form.get("allergens"))
        .split(",")
        .map((v) => v.trim())
        .filter(Boolean),
    };
    run(async () => {
      apply(await api("profile", "PUT", data));
      dialog.current?.close();
    });
  }
  return (
    <>
      <button
        className="account"
        disabled={busy}
        onClick={() => dialog.current?.showModal()}
      >
        <UserRound size={17} />
        {profile ? "Profile" : "Sign in"}
      </button>
      <dialog
        ref={dialog}
        aria-labelledby="account-title"
        onClose={() => {
          setSignup(false);
          setNotice("");
        }}
        onCancel={(e) => {
          if (busy) e.preventDefault();
        }}
      >
        <button
          className="close"
          aria-label="Close"
          disabled={busy}
          onClick={() => dialog.current?.close()}
        >
          <X size={20} />
        </button>
        <small>
          {profile?.kind === "demo" ? "DEMO · 1 HOUR" : "TWIGGY GENIE"}
        </small>
        <h2 id="account-title">
          {profile
            ? "Your preferences"
            : signup
              ? "Create account"
              : "Welcome back"}
        </h2>
        <form
          key={profile ? "profile" : signup ? "signup" : "login"}
          onSubmit={submit}
        >
          <fieldset disabled={busy}>
            {profile ? (
              <>
                <label>
                  Delivery city
                  <select name="city" defaultValue={profile.city}>
                    {Array.from(new Set([...cities, profile.city])).map((c) => (
                      <option key={c}>{c}</option>
                    ))}
                  </select>
                </label>
                <label>
                  Delivery address
                  <input
                    name="address"
                    maxLength={500}
                    placeholder="Flat, building and street"
                    defaultValue={profile.address}
                  />
                </label>
                <label>
                  Diet
                  <select name="diet" defaultValue={profile.diet}>
                    <option value="veg">Vegetarian</option>
                    <option value="jain">Jain</option>
                    <option value="eggetarian">Eggetarian</option>
                    <option value="nonveg">Non-vegetarian</option>
                  </select>
                </label>
                <label>
                  Allergens, separated by commas
                  <input
                    name="allergens"
                    placeholder="Peanut, milk"
                    defaultValue={profile.allergens.join(", ")}
                  />
                </label>
                <label>
                  Default budget (₹)
                  <input
                    name="budget"
                    type="number"
                    min={1}
                    max={2147483647}
                    required
                    defaultValue={profile.budget}
                  />
                </label>
                <p>
                  Preferences are saved for future ordering. The menu still
                  shows all dishes.
                </p>
                <button className="primary">Save preferences</button>
                <button
                  type="button"
                  onClick={() =>
                    run(async () => {
                      await api("auth/logout", "POST");
                      setProfile(null);
                      selectCity("Bengaluru");
                      dialog.current?.close();
                    })
                  }
                >
                  Sign out
                </button>
              </>
            ) : (
              <>
                <label>
                  Email
                  <input
                    name="email"
                    autoComplete="email"
                    required
                    type="email"
                  />
                </label>
                <label>
                  Password
                  <input
                    name="password"
                    type="password"
                    autoComplete={signup ? "new-password" : "current-password"}
                    placeholder="At least 8 characters"
                    minLength={8}
                    maxLength={128}
                    required
                  />
                </label>
                <button className="primary">
                  {signup ? "Create account" : "Sign in"}
                </button>
                <button type="button" onClick={() => authenticate("demo")}>
                  Try a demo account
                </button>
                <button
                  type="button"
                  className="switch"
                  onClick={() => {
                    setSignup(!signup);
                    setNotice("");
                  }}
                >
                  {signup
                    ? "Already registered? Sign in"
                    : "New here? Create account"}
                </button>
              </>
            )}
          </fieldset>
        </form>
        {notice && <p role="alert">{notice}</p>}
      </dialog>
    </>
  );
}
