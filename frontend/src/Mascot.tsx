import "./mascot.css";
export function Mascot({ mood = "hello" }: { mood?: string }) {
  return (
    <svg
      className={"mascot " + mood}
      viewBox="-14 -8 132 106"
      fill="none"
      strokeLinecap="round"
      strokeLinejoin="round"
      strokeWidth={4}
      role="img"
      aria-label="Genie"
    >
      <ellipse cx="52" cy="89" rx="30" ry="4" fill="#10261c" opacity=".2" />
      <g className="hoverGenie">
        <g stroke="#10261c">
          <path className="wave" d="M24 60Q0 72 -2 44m-4 -4 4 5 5-7" />
          <path d="M80 60q20 10 20 1" />
          <use href="/genie.svg#bowl" />
          <use href="/genie.svg#cheeks" />
          {mood === "happy" ? (
            <path d="M30 57q6 -9 12 0m20 0q6 -9 12 0" />
          ) : (
            <use className="blink" href="/genie.svg#eyes" />
          )}
          {mood === "speaking" ? (
            <ellipse
              className="talk"
              cx="52"
              cy="65"
              rx="6"
              ry="4"
              fill="#10261c"
            />
          ) : mood === "unsure" ? (
            <path d="M46 66q6 -7 12 0" />
          ) : (
            <use href="/genie.svg#smile" />
          )}
        </g>
        {mood === "thinking" ? (
          [38, 52, 66].map((x, i) => (
            <circle
              key={x}
              className="ponder"
              style={{ animationDelay: i * 0.16 + "s" }}
              cx={x}
              cy="17"
              r="4"
              fill="#0b6b43"
            />
          ))
        ) : (
          <use className="steam" href="/genie.svg#steam" />
        )}
        <use className="glint" href="/genie.svg#stars" />
      </g>
    </svg>
  );
}
