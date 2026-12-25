import { useRef, useState, type PointerEvent } from "react";
import "./loader.css";

const ink = { stroke: "#2b1220", strokeWidth: 3 };
/* Drawn around 0,0 so that each one can fall and spin on its own centre. */
const ingredients = [
  <circle key="tomato" r="7" fill="#e2453c" {...ink} />,
  <path key="chilli" d="M-9 -4Q2 10 10 3Q2 4 -4 -7Z" fill="#c4263e" {...ink} />,
  <path key="lime" d="M-9 -3A9 9 0 0 0 9 -3Z" fill="#ffc642" {...ink} />,
  <g key="onion" fill="none">
    <circle r="7" stroke="#2b1220" strokeWidth="7" />
    <circle r="7" stroke="#f6d5e3" strokeWidth="2.5" />
  </g>,
  <rect
    key="paneer"
    x="-6"
    y="-6"
    width="12"
    height="12"
    rx="2"
    fill="#fff"
    {...ink}
  />,
];
const praise = [
  "Nice toss!",
  "Smells good!",
  "A pinch more?",
  "Perfect spice!",
  "Chef’s kiss!",
];
type Drop = { id: number; x: number };
/**
 * The one loading screen of the app: Genie's bowl, cooking while you wait.
 * It leans towards the pointer, and a tap or a key press tosses in an ingredient.
 */
export function Loader({ label, small }: { label?: string; small?: boolean }) {
  const [drops, toss] = useState<Drop[]>([]);
  const [count, add] = useState(0);
  const bowl = useRef<HTMLButtonElement>(null);
  function lean(e: PointerEvent<HTMLDivElement>) {
    const box = bowl.current?.getBoundingClientRect();
    if (!box) return;
    const away = (e.clientX - box.left - box.width / 2) / box.width;
    const turn = Math.max(-1, Math.min(1, away)) * 14;
    bowl.current?.style.setProperty("--lean", turn + "deg");
  }
  return (
    <div
      className={"loader" + (small ? " small" : "")}
      onPointerMove={lean}
      onPointerLeave={() => bowl.current?.style.setProperty("--lean", "0deg")}
    >
      <button
        ref={bowl}
        type="button"
        className="loaderBowl"
        aria-label="Toss in an ingredient while you wait"
        onClick={() => {
          add(count + 1);
          // A fast tapper sees the newest few. The rest are already in the bowl.
          toss((old) => [
            ...old.slice(-7),
            { id: count, x: 32 + Math.random() * 40 },
          ]);
        }}
      >
        <svg
          viewBox="0 -34 104 126"
          fill="none"
          strokeLinecap="round"
          strokeLinejoin="round"
          aria-hidden="true"
        >
          <ellipse cx="52" cy="86" rx="31" ry="4" fill="#2b1220" opacity=".2" />
          {[0, 1, 2].map((i) => (
            <g key={i} transform={`translate(${36 + i * 16} 30)`}>
              <g className="falls" style={{ animationDelay: i * 0.5 + "s" }}>
                {ingredients[i]}
              </g>
            </g>
          ))}
          {drops.map((d) => (
            <g key={d.id} transform={`translate(${d.x} 30)`}>
              <g
                className="tossed"
                onAnimationEnd={() =>
                  toss((old) => old.filter((o) => o.id !== d.id))
                }
              >
                {ingredients[d.id % ingredients.length]}
              </g>
            </g>
          ))}
          <g className="leans">
            <g
              key={count}
              className={count ? "gulp" : undefined}
              strokeWidth={4}
            >
              <use href="/genie.svg#bowl" />
              <use href="/genie.svg#cheeks" />
              <use href="/genie.svg#eyes" />
              <use href="/genie.svg#smile" />
            </g>
          </g>
        </svg>
      </button>
      {label && (
        <p role="status">
          {label}
          <span className="simmer" aria-hidden="true" />
        </p>
      )}
      {!small && (
        <small aria-hidden="true">
          {count
            ? `${praise[(count - 1) % praise.length]} ${count} ${count === 1 ? "ingredient" : "ingredients"} in.`
            : "Tap the bowl to add an ingredient"}
        </small>
      )}
    </div>
  );
}
