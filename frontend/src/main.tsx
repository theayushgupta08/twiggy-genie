import { Account } from "./Account";
import { useEffect, useState } from "react";
import { createRoot } from "react-dom/client";
import {
  ChevronDown,
  Clock3,
  Leaf,
  MapPin,
  Search,
  Sparkles,
  IndianRupee,
} from "lucide-react";
import { filterMenu, type Catalogue } from "./menu";
import "@fontsource-variable/plus-jakarta-sans";
import "./style.css";

function App() {
  const [data, setData] = useState<Catalogue>();
  const [failed, setFailed] = useState(false);
  const [city, setCity] = useState("Bengaluru");
  const [query, setQuery] = useState("");
  const [veg, setVeg] = useState(false);
  const [budget, setBudget] = useState(false);
  const [limit, setLimit] = useState(12);
  useEffect(() => {
    setLimit(12);
  }, [city, veg, budget, query]);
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
  const dishes = filterMenu(data?.dishes ?? [], query, veg, budget);
  function clear() {
    setQuery("");
    setVeg(false);
    setBudget(false);
  }
  return (
    <>
      <header>
        <nav>
          <strong>
            <span>
              <Sparkles size={22} />
            </span>
            Twiggy <b>Genie</b>
          </strong>
          <label className="location">
            <MapPin size={18} />
            <select
              aria-label="City"
              value={city}
              onChange={(e) => setCity(e.target.value)}
            >
              {(data?.cities ?? [city]).map((c) => (
                <option key={c}>{c}</option>
              ))}
            </select>
            <ChevronDown size={16} />
          </label>
          <Account cities={data?.cities ?? []} selectCity={setCity} />
        </nav>
      </header>
      <main>
        <small>EXPLORE / SYNTHETIC MENU</small>
        <h1>
          What are you <em>craving?</em>
        </h1>
        <div className="tools">
          <label className="search">
            <Search size={20} />
            <input
              type="search"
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
          <button aria-pressed={budget} onClick={() => setBudget(!budget)}>
            <IndianRupee size={16} />
            Under ₹300
          </button>
        </div>
        {failed ? (
          <p role="alert">
            Menu unavailable.{" "}
            <button onClick={() => location.reload()}>Retry</button>
          </p>
        ) : !data ? (
          <p role="status">Loading menu…</p>
        ) : !dishes.length ? (
          <p role="status">
            No dishes match. <button onClick={clear}>Clear filters</button>
          </p>
        ) : (
          <>
            <p role="status">
              {dishes.length} dishes ·{" "}
              {new Set(dishes.map((d) => d.restaurant_id)).size} restaurants
            </p>
            <section aria-label="Menu">
              {dishes.slice(0, limit).map((d) => (
                <article key={city + d.id}>
                  <div className="photo">
                    <img src={"/food/" + d.photo + ".jpg"} alt="" />
                    <span className={d.diet === "Veg" ? "green" : "brown"}>
                      ● {d.diet}
                    </span>
                  </div>
                  <div className="info">
                    <div className="line">
                      {d.restaurant}
                      {!d.is_open && " · Closed"}
                      <span>
                        <Clock3 size={14} /> {d.prep_minutes} min prep
                      </span>
                    </div>
                    <h2>
                      {d.name}
                      <span>₹{d.price_inr}</span>
                    </h2>
                    <div className="allergens">
                      {d.allergens.length
                        ? "Contains " + d.allergens.join(", ").toLowerCase()
                        : "No listed allergens"}
                      {d.jain && " · Jain"}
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
          Sample dishes and illustrative photos · Ordering is unavailable in
          this preview.
        </footer>
      </main>
    </>
  );
}
createRoot(document.getElementById("root")!).render(<App />);
