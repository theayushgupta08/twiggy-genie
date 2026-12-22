import { ArrowRight, Mic, ShieldCheck, Users, Languages } from "lucide-react";
import { useState } from "react";
import "./brand.css";
const plates = [
  ["samosa", "Crispy samosas"],
  ["pizza", "Cheesy pizza"],
  ["ramen", "Spicy ramen"],
  ["curry", "Paneer curry"],
];
export function Landing({ start }: { start: (menu: boolean) => void }) {
  const hour = new Date(Date.now() + 19800000).getUTCHours();
  const [pick, choose] = useState(0);
  return (
    <div className="landing">
      <div className="hero">
        <div>
          <small>
            {hour < 11
              ? "GOOD MORNING"
              : hour < 16
                ? "GOOD AFTERNOON"
                : "GOOD EVENING"}{" "}
            · MEET GENIE
          </small>
          <h1>
            What are you <em>craving?</em>
          </h1>
          <p>
            Tell me what sounds good, how much you want to spend and what to
            avoid. I’ll find a meal that fits.
          </p>
          <div className="heroActions">
            <button onClick={() => start(false)}>
              <Mic size={20} />
              Talk to Genie
            </button>
            <button onClick={() => start(true)}>
              Explore restaurants <ArrowRight size={18} />
            </button>
          </div>
          <p className="summonHint">Tip · Press Space twice to open Genie</p>
          <p className="cities">
            Bengaluru · Chennai · Delhi · Hyderabad · Mumbai · Pune
          </p>
        </div>
        <div className="orbit" aria-hidden="true">
          <img className="buddy" src="/genie.svg" alt="" />
          {plates.map(([id]) => (
            <img key={id} src={"/food/" + id + ".jpg"} alt="" />
          ))}
          <div>Hi, I’m Genie!</div>
        </div>
      </div>
      <div className="benefits">
        {[
          [Languages, "Say it your way", "English, हिन्दी or Hinglish"],
          [ShieldCheck, "Your food rules", "Diet, budget and allergy checks"],
          [Users, "Better together", "Share a cart with friends"],
        ].map(([Icon, title, message]) => {
          const Mark = Icon as typeof Users;
          return (
            <div key={String(title)}>
              <Mark />
              <div>
                <b>{String(title)}</b>
                <br />
                {String(message)}
              </div>
            </div>
          );
        })}
      </div>
      <div className="taste">
        <small>HOW IT WORKS</small>
        <h2>Pick a craving. I’ll take it from there.</h2>
        <div className="samples">
          {plates.map(([id, name], i) => (
            <button
              key={id}
              aria-pressed={pick === i}
              onClick={() => choose(i)}
            >
              <img src={"/food/" + id + ".jpg"} alt="" />
              {name}
            </button>
          ))}
        </div>
        <p aria-live="polite">“{plates[pick][1]} under ₹300, please.”</p>
        <p>
          I’ll check your preferences, suggest a match and let you review every
          item before you order.
        </p>
        <button onClick={() => start(false)}>
          Try it with Genie <ArrowRight size={18} />
        </button>
      </div>
    </div>
  );
}
