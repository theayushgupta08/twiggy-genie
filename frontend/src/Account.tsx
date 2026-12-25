import { toast } from "./toasts";
import { Comfort } from "./Comfort";
import { LABELLED, others, unlabelled } from "./allergies";
import { Notice, explain, friendly } from "./feedback";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { UserRound, X } from "lucide-react";

export type Profile = {
  kind: "demo" | "member" | "eval";
  city: string;
  address: string;
  budget: number;
  diet: string;
  allergens: string[];
};
type Props = {
  profile: Profile | null;
  setProfile: (p: Profile | null) => void;
  cities: string[];
  selectCity: (city: string, signed: boolean) => void;
};

async function api(path: string, method = "GET", data?: unknown) {
  const response = await fetch("/api/" + path, {
    method,
    headers: { "Content-Type": "application/json", "X-Twiggy": "web" },
    body: JSON.stringify(data),
  });
  if (response.status === 401 && method === "GET") return null;
  const value = await response.json();
  if (!response.ok)
    throw new Notice(
      path === "auth/login" && [400, 401, 403].includes(response.status)
        ? "Check your email and password and try again."
        : explain(
            response.status,
            value.detail,
            "Please check the information you entered.",
          ),
    );
  return value;
}

export function Account({ profile, setProfile, cities, selectCity }: Props) {
  const dialog = useRef<HTMLDialogElement>(null);

  const [config, setConfig] = useState({
    google: false,
    email: false,
    delete: false,
  });
  const [step, setStep] = useState(0);
  const [show, setShow] = useState(false);
  const [reset, setReset] = useState(false);
  const [password, setPassword] = useState("");
  const [email, setEmail] = useState("");
  const [remove, setRemove] = useState(false);
  function clearSensitive() {
    setStep(0);
    setRemove(false);
    setShow(false);
    setReset(false);
    setPassword("");
    setEmail("");
    setSignup(false);
  }
  function signedOut() {
    setProfile(null);
    selectCity("Bengaluru", false);
    dialog.current?.close();
  }
  function mail(purpose: string) {
    void run(purpose, async () => {
      await api("account/email/" + purpose, "POST", { email });
      toast("If your address is eligible, check your inbox.", "info");
      if (purpose === "recover") {
        setSignup(false);
        setReset(true);
        setPassword("");
      }
    });
  }
  const [signup, setSignup] = useState(false);
  // The button that was pressed, so only that one shows it is working.
  const [working, setWorking] = useState("load");
  const busy = !!working;
  function apply(p: Profile | null) {
    setProfile(p);
    selectCity(p?.city ?? "Bengaluru", !!p);
  }
  useEffect(() => {
    api("account/options")
      .then(setConfig)
      .catch(() => {});
    api("profile")
      .then(apply)
      .catch(() => {
        toast("Unable to load profile");
        selectCity("Bengaluru", false);
      })
      .finally(() => setWorking(""));
  }, []);
  useEffect(() => {
    function open() {
      dialog.current?.showModal();
    }
    window.addEventListener("twiggy:account", open);
    return () => window.removeEventListener("twiggy:account", open);
  }, []);
  async function run(button: string, work: () => Promise<void>) {
    setWorking(button);
    try {
      await work();
    } catch (error) {
      toast(friendly(error, "We couldn’t finish that. Please try again."));
    } finally {
      setWorking("");
    }
  }
  function authenticate(action: string, credentials?: unknown) {
    return run(action === "demo" ? "demo" : "submit", async () => {
      const result = await api("auth/" + action, "POST", credentials);
      setPassword("");
      setShow(false);
      setReset(false);
      if (result.status === "confirm_email") {
        setPassword("");
        setShow(false);
        setSignup(false);
        toast("Confirm your email, then sign in.", "info");
        return;
      }
      const account = await api("profile");
      if (!account)
        throw Error("Session unavailable. Check your cookie settings.");
      apply(account);
      if (
        account.kind === "member" &&
        !account.address &&
        (action === "signup" ||
          localStorage.getItem("twiggy-onboard") !== "done")
      )
        setStep(1);
      else dialog.current?.close();
    });
  }
  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    if (reset)
      return run("submit", async () => {
        await api("account/reset", "POST", {
          email,
          code: form.get("code"),
          password,
        });
        setReset(false);
        setPassword("");
        toast("Password updated. Sign in again.", "done");
      });
    if (!profile)
      return authenticate(signup ? "signup" : "login", {
        ...Object.fromEntries(form),
        remember: form.has("remember"),
      });
    if (step > 0 && step < 3) {
      setStep(step + 1);
      return;
    }
    const data = {
      ...Object.fromEntries(form),
      budget: Number(form.get("budget")),
      allergens: form.getAll("allergens").map(String),
    };
    run("submit", async () => {
      apply(await api("profile", "PUT", data));
      if (step) localStorage.setItem("twiggy-onboard", "done");
      dialog.current?.close();
    });
  }
  return (
    <>
      <button
        className="account"
        disabled={busy && !!profile}
        onClick={() => dialog.current?.showModal()}
      >
        <UserRound size={17} />
        {profile ? "Profile" : "Sign in"}
      </button>
      <dialog
        ref={dialog}
        className="identity"
        onClose={clearSensitive}
        aria-labelledby="account-title"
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
        <img className="brandMark" src="/genie.svg" alt="" />
        <small>
          {profile?.kind === "demo" ? "DEMO · 1 HOUR" : "TWIGGY GENIE"}
        </small>
        <h2 id="account-title">
          {reset
            ? "Reset password"
            : profile
              ? step
                ? [
                    "",
                    "Where should we deliver?",
                    "What do you enjoy eating?",
                    "Anything to avoid?",
                  ][step]
                : "Your preferences"
              : signup
                ? "Create account"
                : "Sign in to continue"}
        </h2>
        {step > 0 && (
          <div className="setup">
            <small>STEP {step} OF 3</small>
            <progress value={step} max="3" />
          </div>
        )}
        <form
          key={
            profile
              ? "profile" + profile.address + profile.allergens
              : signup
                ? "signup"
                : "login"
          }
          onSubmit={submit}
        >
          <fieldset disabled={busy}>
            {profile ? (
              <>
                <div hidden={!!step && step !== 1}>
                  <label>
                    Delivery city
                    <select name="city" defaultValue={profile.city}>
                      {Array.from(new Set([...cities, profile.city])).map(
                        (c) => (
                          <option key={c}>{c}</option>
                        ),
                      )}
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
                </div>
                <div hidden={!!step && step !== 2}>
                  <label>
                    Diet
                    <select name="diet" defaultValue={profile.diet}>
                      <option value="veg">Vegetarian</option>
                      <option value="jain">Jain</option>
                      <option value="eggetarian">Eggetarian</option>
                      <option value="nonveg">Non-vegetarian</option>
                    </select>
                  </label>
                </div>
                <div hidden={!!step && step !== 3}>
                  <div role="group" aria-labelledby="allergy-title">
                    <span id="allergy-title">Allergies</span>
                    <div className="allergyPicks">
                      {[
                        ...LABELLED,
                        ...others(profile.allergens).map((a) => [a, a]),
                      ].map(([value, label]) => (
                        <label key={value}>
                          <input
                            type="checkbox"
                            name="allergens"
                            value={value}
                            defaultChecked={profile.allergens.includes(value)}
                          />
                          {label}
                        </label>
                      ))}
                    </div>
                    <small>
                      {unlabelled(profile.allergens).length
                        ? `Our menus don’t label ${unlabelled(profile.allergens).join(", ")}, so every dish is blocked. Untick it to order, and check with the restaurant yourself.`
                        : "Tick what you avoid, or leave them all empty. Menus label only these."}
                    </small>
                  </div>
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
                </div>
                <button className="primary" aria-busy={working === "submit"}>
                  {step && step < 3 ? "Continue" : "Save preferences"}
                </button>
                {step > 1 && (
                  <button type="button" onClick={() => setStep(step - 1)}>
                    Back
                  </button>
                )}
                <div className="session" hidden={step > 0}>
                  <Comfort />
                  <h3>Your account</h3>
                  <button
                    type="button"
                    aria-busy={working === "logout"}
                    onClick={() =>
                      run("logout", async () => {
                        await api("auth/logout", "POST");
                        setProfile(null);
                        selectCity("Bengaluru", false);
                        dialog.current?.close();
                      })
                    }
                  >
                    Sign out
                    <small>On this device only</small>
                  </button>
                  <button
                    type="button"
                    aria-busy={working === "everywhere"}
                    onClick={() =>
                      run("everywhere", async () => {
                        await api("account/logout-all", "POST");
                        signedOut();
                      })
                    }
                  >
                    Sign out everywhere
                    <small>On every device and connected assistant</small>
                  </button>
                  {(profile.kind === "demo" || config.delete) && (
                    <button
                      type="button"
                      className="danger"
                      onClick={() => setRemove(!remove)}
                    >
                      {profile.kind === "demo"
                        ? "Delete demo data"
                        : "Delete account"}
                      <small>Erases your cart, chats and orders</small>
                    </button>
                  )}
                </div>
              </>
            ) : (
              <>
                <label>
                  Email
                  <input
                    name="email"
                    value={email}
                    onChange={(e) => setEmail(e.target.value)}
                    autoComplete="email"
                    required
                    type="email"
                  />
                </label>
                {reset && (
                  <label>
                    Recovery code
                    <input
                      name="code"
                      autoComplete="one-time-code"
                      required
                      minLength={6}
                      maxLength={12}
                    />
                  </label>
                )}
                <label>
                  {reset ? "New password" : "Password"}
                  <input
                    name="password"
                    type={show ? "text" : "password"}
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    autoComplete={
                      signup || reset ? "new-password" : "current-password"
                    }
                    placeholder="At least 8 characters"
                    minLength={8}
                    maxLength={128}
                    required
                  />
                </label>
                <button
                  type="button"
                  className="switch"
                  onClick={() => setShow(!show)}
                >
                  {show ? "Hide password" : "Show password"}
                </button>
                {(signup || reset) && password && (
                  <p>
                    {password.length < 8
                      ? "At least 8 characters"
                      : password.length >= 14
                        ? "Good length"
                        : "Use 14+ characters for a longer passphrase"}
                  </p>
                )}
                {!reset && (
                  <label className="inlineCheck">
                    <input type="checkbox" name="remember" />
                    Remember me for 7 days
                  </label>
                )}
                <button className="primary" aria-busy={working === "submit"}>
                  {reset
                    ? "Update password"
                    : signup
                      ? "Create account"
                      : "Sign in"}
                </button>
                {config.google && !reset && (
                  <button
                    type="button"
                    onClick={() => location.assign("/api/account/google")}
                  >
                    Continue with Google
                  </button>
                )}
                {config.email && !reset && (
                  <>
                    <button
                      type="button"
                      aria-busy={working === "recover"}
                      onClick={() => mail("recover")}
                    >
                      Forgot password?
                    </button>
                    <button
                      type="button"
                      aria-busy={working === "resend"}
                      onClick={() => mail("resend")}
                    >
                      Resend confirmation
                    </button>
                  </>
                )}
                <p className="disclosure">
                  Try a demo for one hour. No payment or real delivery.
                </p>
                <button
                  type="button"
                  className="demo"
                  aria-busy={working === "demo"}
                  onClick={() => authenticate("demo")}
                >
                  Try a demo account
                </button>
                <button
                  type="button"
                  className="switch"
                  onClick={() => {
                    setReset(false);
                    setShow(false);
                    setPassword("");
                    setSignup(reset ? false : !signup);
                  }}
                >
                  {reset
                    ? "Back to sign in"
                    : signup
                      ? "Already registered? Sign in"
                      : "New here? Create account"}
                </button>
              </>
            )}
          </fieldset>
        </form>
        {remove && profile && (
          <form
            onSubmit={(e) => {
              e.preventDefault();
              const data = Object.fromEntries(new FormData(e.currentTarget));
              run("delete", async () => {
                await api("account", "DELETE", data);
                signedOut();
              });
            }}
          >
            <p>
              This permanently erases this account and its chats, orders, cart
              and preferences.
            </p>
            {profile.kind === "member" && (
              <>
                <label>
                  Email
                  <input name="email" type="email" required />
                </label>
                <label>
                  Current password
                  <input name="password" type="password" required />
                </label>
              </>
            )}
            <label>
              Type DELETE to confirm
              <input name="confirm" required pattern="DELETE" />
            </label>
            <button disabled={busy} aria-busy={working === "delete"}>
              Permanently delete
            </button>
          </form>
        )}
      </dialog>
    </>
  );
}
