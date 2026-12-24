import { Install } from "./Alerts";
import { Landing } from "./Landing";
import { Developers } from "./Developers";
import { Connect } from "./Connect";
import { dragStrips } from "./drag";
import { Room, invite, contribute } from "./Extras";
import { Restaurants, Details, useSaved } from "./Discovery";
import type { Dish } from "./menu";
import { Chat } from "./Chat";
import { useOrders } from "./Orders";
import { useBasket } from "./Cart";
import { Account, type Profile } from "./Account";
import { unlabelled } from "./allergies";
import { useEffect, useRef, useState, type MouseEvent } from "react";
import { createRoot } from "react-dom/client";
import {
  ChevronDown,
  Clock3,
  Leaf,
  MapPin,
  Search,
  Moon,
  Sun,
  Sparkles,
  Utensils,
  IndianRupee,
} from "lucide-react";
import { filterMenu, type Catalogue } from "./menu";
import "@fontsource-variable/anek-latin/wght.css";
import "@fontsource-variable/baloo-2/wght.css";
import "@fontsource-variable/anek-devanagari/wght.css";
import "./style.css";
import "./theme.css";
import "./shopping.css";
import "./comfort.css";
import "./workspace.css";
import "./fresh.css";

dragStrips();
/* Earlier addresses of the menu page. Saved links keep working. */
if (["/dashboard", "/home", "/explore"].includes(location.pathname))
  history.replaceState(null, "", "/menu" + location.search + location.hash);
function App() {
  const [dark, setDark] = useState(
    () => localStorage.getItem("twiggy-theme") === "dark",
  );
  useEffect(() => {
    document.documentElement.dataset.theme = dark ? "dark" : "light";
    localStorage.setItem("twiggy-theme", dark ? "dark" : "light");
  }, [dark]);
  const [profile, setProfile] = useState<Profile | null>(null);
  const [signed, setSigned] = useState(false);
  const [chat, setChat] = useState(!invite && location.pathname === "/genie");
  const [ready, setReady] = useState(false);
  const [, visit] = useState(0);
  // The home page is public. Other pages wait until the session is known.
  const checking = !ready && !signed && location.pathname !== "/";
  const landing = location.pathname === "/" && !invite;
  // Where to go once signed in from the home page.
  const next = useRef("");
  function go(path: string) {
    if (location.pathname !== path) history.pushState(null, "", path);
    setChat(path === "/genie");
    visit((n) => n + 1);
    window.scrollTo({ top: 0 });
  }
  function goHome(e: MouseEvent) {
    // Let the browser handle a new tab. Otherwise move without a reload.
    if (invite || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    if (!signed && location.pathname !== "/") return;
    e.preventDefault();
    go("/");
  }
  function account() {
    window.dispatchEvent(new Event("twiggy:account"));
  }
  function summon() {
    if (!signed) {
      next.current = "/genie";
      account();
      return;
    }
    if (!invite && location.pathname !== "/genie")
      history.pushState(null, "", "/genie");
    setChat(true);
    const calm =
      matchMedia("(prefers-reduced-motion:reduce)").matches ||
      document.documentElement.dataset.motion === "yes";
    window.scrollTo({ top: 0, behavior: calm ? "instant" : "smooth" });
    requestAnimationFrame(() =>
      document
        .querySelector<HTMLInputElement>(".composer input")
        ?.focus({ preventScroll: true }),
    );
  }
  useEffect(() => {
    let prev = -1000;
    function shortcut(e: KeyboardEvent) {
      if (
        e.repeat ||
        e.isComposing ||
        e.ctrlKey ||
        e.metaKey ||
        e.altKey ||
        document.querySelector("dialog[open]") ||
        (e.target as HTMLElement)?.closest(
          "input,textarea,select,button,[contenteditable=true],[role=button],a",
        )
      )
        return;
      if (e.code !== "Space") {
        prev = -1000;
        return;
      }
      if (e.timeStamp - prev < 380) {
        e.preventDefault();
        prev = -1000;
        summon();
      } else prev = e.timeStamp;
    }
    window.addEventListener("keydown", shortcut);
    return () => window.removeEventListener("keydown", shortcut);
  }, [signed]);
  const [result, setResult] = useState("");
  const [data, setData] = useState<Catalogue>();
  const [failed, setFailed] = useState(false);
  const [city, setCity] = useState("Bengaluru");
  const saved = useSaved();
  const [onlySaved, setOnlySaved] = useState(
    location.pathname === "/favourites",
  );
  const [detail, setDetail] = useState<Dish>();
  const [venue, setVenue] = useState<Dish>();
  const [category, setCategory] = useState("");
  useEffect(() => {
    function restore() {
      const path = location.pathname;
      if (path.startsWith("/restaurant/")) {
        setChat(false);
        const id = path.slice(12);
        setVenue(
          data?.dishes.find((d) => encodeURIComponent(d.restaurant_id) === id),
        );
      } else if (path === "/genie") {
        setChat(true);
      } else if (["/menu", "/favourites", "/"].includes(path)) {
        setOnlySaved(path === "/favourites");
        setChat(false);
        setVenue(undefined);
      }
      visit((n) => n + 1);
    }
    function back() {
      if (!invite) restore();
    }
    if (location.pathname.startsWith("/restaurant/")) restore();
    window.addEventListener("popstate", back);
    return () => window.removeEventListener("popstate", back);
  }, [data]);
  function explore() {
    if (chat && !invite)
      history.pushState(
        null,
        "",
        venue
          ? "/restaurant/" + encodeURIComponent(venue.restaurant_id)
          : "/menu",
      );
    setChat(false);
  }
  function choose(d?: Dish) {
    if (!invite)
      history.pushState(
        null,
        "",
        d ? "/restaurant/" + encodeURIComponent(d.restaurant_id) : "/menu",
      );
    if (d) sessionStorage.setItem("last:" + city, d.restaurant_id);
    clear();
    setVenue(d);
    setLimit(30);
    setCategory("");
    window.scrollTo({ top: 0 });
  }
  useEffect(() => {
    setVenue(undefined);
    setCategory("");
    setDetail(undefined);
  }, [city]);
  async function add(d: Dish, q = 1) {
    setDetail(undefined);
    if (invite) {
      setResult(await contribute(d.id));
      document.querySelector(".invite")?.scrollIntoView();
    } else basket.open(d.id, q, d);
  }
  const [query, setQuery] = useState("");
  const [veg, setVeg] = useState(false);
  const [budget, setBudget] = useState(false);
  const [session, setSession] = useState(0);
  const orders: ReturnType<typeof useOrders> = useOrders(signed, session, () =>
    basket.open(),
  );
  const basket = useBasket(session, orders.open, { profile, setProfile });
  const [cuisine, setCuisine] = useState("");
  const [fast, setFast] = useState(false);
  const [rated, setRated] = useState(false);
  const [openOnly, setOpenOnly] = useState(false);
  const [limit, setLimit] = useState(12);
  useEffect(() => {
    setLimit(12);
  }, [city, veg, budget, query, cuisine, fast, rated, openOnly]);
  useEffect(() => {
    const controller = new AbortController();
    setData(undefined);
    setFailed(false);
    fetch("/api/catalogue?city=" + encodeURIComponent(city), {
      signal: controller.signal,
    })
      .then(async (response) => {
        if (!response.ok) throw Error();
        const menu: Catalogue = await response.json();
        if (controller.signal.aborted) return;
        setData(menu);
      })
      .catch(() => {
        if (!controller.signal.aborted) setFailed(true);
      });
    return () => controller.abort();
  }, [city]);
  const dishes = filterMenu(data?.dishes ?? [], query, veg, budget).filter(
    (d) =>
      (!venue || venue.restaurant_id === d.restaurant_id) &&
      (!category || (category === "Jain" ? d.jain : d.diet === category)) &&
      (!onlySaved ||
        saved.ids.includes(d.id) ||
        saved.ids.includes(d.restaurant_id)) &&
      (!cuisine || d.cuisine === cuisine) &&
      (!fast || d.eta_minutes <= 30) &&
      (!rated || d.restaurant_rating >= 4) &&
      (!openOnly || d.is_open),
  );
  useEffect(() => {
    if (!signed) return;
    if (location.pathname === "/orders") orders.open();
    else if (["/cart", "/checkout"].includes(location.pathname)) basket.open();
    else if (location.pathname === "/login") go("/genie");
  }, [signed]);
  const cuisines = Array.from(
    new Set(data?.dishes.map((d) => d.cuisine)),
  ).sort();
  function clear() {
    setOnlySaved(false);
    setCategory("");
    setQuery("");
    setVeg(false);
    setBudget(false);
    setFast(false);
    setCuisine("");
    setRated(false);
    setOpenOnly(false);
  }
  return (
    <>
      <header className={checking ? "checking" : signed ? "" : "guest"}>
        <nav>
          <a
            href="/"
            onClick={goHome}
            className="wordmark"
            aria-label="Twiggy Genie"
          >
            <img alt="" src="/genie.svg" />
            Twiggy <b>Genie</b>
          </a>
          {signed && (
            <label className="location">
              <MapPin size={18} />
              <select
                aria-label="City"
                value={city}
                onChange={(e) => {
                  if (venue) choose();
                  setCity(e.target.value);
                }}
              >
                {(data?.cities ?? [city]).map((c) => (
                  <option key={c}>{c}</option>
                ))}
              </select>
              <ChevronDown size={16} />
            </label>
          )}
          <Account
            profile={profile}
            setProfile={setProfile}
            cities={data?.cities ?? []}
            selectCity={(c, user) => {
              if (!ready) {
                if (!user && location.pathname !== "/") account();
                if (
                  user &&
                  ["/profile", "/onboarding", "/settings"].includes(
                    location.pathname,
                  )
                )
                  account();
              }
              // Reopening the home page stays there. Signing in on it moves on.
              const path =
                next.current ||
                (ready && location.pathname === "/" ? "/genie" : "");
              if (user && !signed && !invite && path) go(path);
              if (!user && !ready && next.current) account();
              if (!user && signed && !invite) go("/");
              // Keep the choice until someone signs in, however fast they clicked.
              if (user) next.current = "";
              setReady(true);
              setSigned(user);
              setCity(c);
              setSession((n) => n + 1);
            }}
          />
          {signed && orders.button}
          {signed && basket.button}
        </nav>
      </header>
      {orders.panel}
      {orders.pill}
      {orders.toast}
      {basket.panel}
      <main className={signed && chat && !invite ? "geniePage" : ""}>
        {checking ? (
          <p className="opening" role="status">
            Opening Twiggy Genie…
          </p>
        ) : (
          <>
            {(!signed || landing) && (
              <Landing
                start={(menu, request) => {
                  if (request)
                    sessionStorage.setItem("twiggy:request", request);
                  const path = menu ? "/menu" : "/genie";
                  if (signed) go(path);
                  else {
                    next.current = path;
                    if (ready) account();
                  }
                }}
              />
            )}
            {signed && (
              <div className="signedIn" hidden={landing}>
                {invite && (
                  <div className="invite">
                    <p role="status">
                      Group order · Add dishes from the menu. {result}{" "}
                      <a href="/">Leave group</a>
                    </p>
                    <Room code={invite} />
                  </div>
                )}
                <div className="modes">
                  <button aria-pressed={chat} onClick={summon}>
                    <Sparkles size={17} /> Ask Genie
                  </button>
                  <button aria-pressed={!chat} onClick={explore}>
                    <Utensils size={16} /> Menu
                  </button>
                  <button
                    className="theme"
                    aria-label={dark ? "Light mode" : "Dark mode"}
                    onClick={() => setDark(!dark)}
                  >
                    {dark ? <Sun size={18} /> : <Moon size={18} />}
                  </button>
                </div>
                <div hidden={!chat}>
                  <Chat
                    active={chat}
                    menu={(vegetarian) => {
                      if (vegetarian) {
                        choose();
                        setVeg(true);
                        setChat(false);
                      } else explore();
                    }}
                    key={session}
                    cart={basket}
                    orders={orders.open}
                  />
                </div>
                {!chat && (
                  <button
                    className="genieFab"
                    onClick={summon}
                    aria-label="Open Genie"
                    title="Press Space twice"
                  >
                    <img alt="" src="/genie.svg" />
                  </button>
                )}
                <div hidden={chat}>
                  {detail && (
                    <Details
                      dish={detail}
                      close={() => setDetail(undefined)}
                      group={!!invite}
                      add={(q) => add(detail, q)}
                    />
                  )}
                  {venue ? (
                    <div className="cover">
                      <button onClick={() => choose()}>
                        ← All restaurants
                      </button>
                      <h1>{venue.restaurant}</h1>
                      <p>
                        {venue.city} · {venue.cuisine} ·{" "}
                        <b className="key">
                          ★ {venue.restaurant_rating.toFixed(1)}
                        </b>{" "}
                        ·{" "}
                        <b
                          className={venue.is_open ? "key open" : "key closed"}
                        >
                          {venue.is_open ? "Open now" : "Closed"}
                        </b>
                      </p>
                      <img alt="" src={"/food/" + venue.photo + ".jpg"} />
                    </div>
                  ) : (
                    <>
                      <h1 className="menuTitle">
                        Menu in <em>{city}</em>
                      </h1>
                      <p className="deliverTo">
                        {profile?.address ? (
                          <>
                            Delivering to{" "}
                            <b className="key">
                              {profile.address} · {profile.city}
                            </b>
                          </>
                        ) : (
                          "Add a delivery address before checkout."
                        )}{" "}
                        <button onClick={account}>
                          {profile?.address ? "Change" : "Add address"}
                        </button>
                      </p>
                      {!!profile && profile.city !== city && (
                        <p className="blocked" role="status">
                          You’re browsing {city}, but your delivery address is
                          in <b className="key">{profile.city}</b>. You can
                          order once they match.
                          <span>
                            <button onClick={() => setCity(profile.city)}>
                              Back to {profile.city}
                            </button>
                            <button onClick={account}>Change address</button>
                          </span>
                        </p>
                      )}
                      {!!unlabelled(profile?.allergens ?? []).length && (
                        <p className="blocked" role="alert">
                          Our menus don’t label{" "}
                          <b className="key">
                            {unlabelled(profile!.allergens).join(", ")}
                          </b>
                          , which is in your allergies. You can’t add food until
                          you change it.{" "}
                          <button onClick={account}>Edit allergies</button>
                        </p>
                      )}
                      {data?.dishes
                        .filter(
                          (d) =>
                            d.restaurant_id ===
                            sessionStorage.getItem("last:" + city),
                        )
                        .slice(0, 1)
                        .map((d) => (
                          <button
                            className="resumeMenu"
                            key={d.id}
                            onClick={() => choose(d)}
                          >
                            Back to {d.restaurant} →
                          </button>
                        ))}
                      <Restaurants
                        items={data?.dishes ?? []}
                        choose={choose}
                        saved={saved}
                      />
                    </>
                  )}
                  <datalist id="quickResults">
                    {[...new Set(dishes.flatMap((d) => [d.restaurant, d.name]))]
                      .slice(0, 10)
                      .map((name) => (
                        <option key={name} value={name} />
                      ))}
                  </datalist>
                  <div className="tools">
                    <label className="search">
                      <Search size={20} />
                      <input
                        type="search"
                        list="quickResults"
                        placeholder="Search dishes or restaurants"
                        aria-label="Search dishes or restaurants"
                        value={query}
                        onChange={(e) => setQuery(e.target.value)}
                      />
                    </label>
                    <button aria-pressed={veg} onClick={() => setVeg(!veg)}>
                      <Leaf size={17} />
                      Veg only
                    </button>
                    <button
                      aria-pressed={budget}
                      onClick={() => setBudget(!budget)}
                    >
                      <IndianRupee size={16} />
                      Under ₹300
                    </button>
                  </div>
                  <div className="filterBar">
                    <select
                      aria-label="Cuisine"
                      value={cuisine}
                      onChange={(e) => setCuisine(e.target.value)}
                    >
                      <option value="">All cuisines</option>
                      {cuisines.map((c) => (
                        <option key={c}>{c}</option>
                      ))}
                    </select>
                    <button aria-pressed={fast} onClick={() => setFast(!fast)}>
                      Within 30 min
                    </button>
                    <button
                      aria-pressed={rated}
                      onClick={() => setRated(!rated)}
                    >
                      ★ 4.0+
                    </button>
                    <button
                      aria-pressed={openOnly}
                      onClick={() => setOpenOnly(!openOnly)}
                    >
                      Open now
                    </button>
                    <button
                      aria-pressed={onlySaved}
                      onClick={() => setOnlySaved(!onlySaved)}
                    >
                      Saved on device
                    </button>
                    {(onlySaved ||
                      cuisine ||
                      fast ||
                      rated ||
                      veg ||
                      budget ||
                      query ||
                      openOnly) && <button onClick={clear}>Reset</button>}
                  </div>
                  {venue && (
                    <div className="categories">
                      {["", "Veg", "Jain", "Egg", "Non-veg"].map((c) => (
                        <button
                          key={c}
                          aria-pressed={category === c}
                          onClick={() => setCategory(c)}
                        >
                          {c || "All dishes"}
                        </button>
                      ))}
                    </div>
                  )}
                  {failed ? (
                    <p role="alert">
                      Menu unavailable.{" "}
                      <button onClick={() => location.reload()}>Retry</button>
                    </p>
                  ) : !data ? (
                    <div
                      role="status"
                      className="skeleton"
                      aria-label="Loading menu"
                    >
                      {[1, 2, 3, 4].map((i) => (
                        <div key={i} />
                      ))}
                    </div>
                  ) : !dishes.length ? (
                    <p role="status">
                      No dishes match.{" "}
                      <button onClick={clear}>Clear filters</button>
                    </p>
                  ) : (
                    <>
                      <p role="status">
                        <b className="key">
                          {dishes.length}{" "}
                          {dishes.length === 1 ? "dish" : "dishes"}
                        </b>{" "}
                        ·{" "}
                        {venue
                          ? venue.restaurant
                          : new Set(dishes.map((d) => d.restaurant_id)).size +
                            " restaurants"}{" "}
                        · ETAs to the city centre
                      </p>
                      <section aria-label="Menu">
                        {dishes.slice(0, limit).map((d) => (
                          <article key={city + d.id}>
                            <div className="photo">
                              {saved.heart(d.id, d.name)}
                              <img
                                loading="lazy"
                                src={"/food/" + d.photo + ".jpg"}
                                alt=""
                              />
                              <span
                                className={d.diet === "Veg" ? "green" : "brown"}
                              >
                                ● {d.diet}
                              </span>
                            </div>
                            <div className="info">
                              <div className="line">
                                <button
                                  className="restaurant"
                                  onClick={() => {
                                    choose(d);
                                  }}
                                >
                                  {d.restaurant}
                                </button>
                                <span>
                                  <Clock3 size={14} />{" "}
                                  {d.is_open
                                    ? d.eta_minutes + " min"
                                    : "Closed"}
                                </span>
                              </div>
                              <h2>
                                <button
                                  className="nameButton"
                                  onClick={() => setDetail(d)}
                                >
                                  {d.name}
                                </button>
                                <span>₹{d.price_inr}</span>
                              </h2>
                              <div className="allergens">
                                {d.allergens.length
                                  ? "Contains " +
                                    d.allergens.join(", ").toLowerCase()
                                  : "No listed allergens"}
                                {d.jain && " · Jain"}
                              </div>
                              <div className="dishAction">
                                <span>
                                  ★ {d.restaurant_rating.toFixed(1)} ·{" "}
                                  {d.cuisine}
                                </span>
                                <button
                                  disabled={!d.is_open || basket.busy}
                                  aria-label={"Add " + d.name}
                                  onClick={() => add(d)}
                                >
                                  {d.is_open
                                    ? invite
                                      ? "Add to group"
                                      : "Add +"
                                    : "Closed"}
                                </button>
                              </div>
                            </div>
                          </article>
                        ))}
                      </section>
                      {limit < dishes.length && (
                        <button
                          style={{ margin: "24px auto" }}
                          onClick={() => setLimit(limit + 12)}
                        >
                          Show more dishes
                        </button>
                      )}
                    </>
                  )}
                  <footer>
                    Photos are for illustration. Check ingredients before
                    ordering.
                  </footer>
                </div>
              </div>
            )}
          </>
        )}
        <div className="proof">
          <Install />
          <a href="/developers">Connect MCP</a>
        </div>
      </main>
    </>
  );
}
createRoot(document.getElementById("root")!).render(
  location.pathname === "/developers" ? (
    <Developers />
  ) : location.pathname === "/connect" ? (
    <Connect />
  ) : (
    <App />
  ),
);
