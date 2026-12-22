import { useState } from "react";
const options = [
  ["motion", "Reduce motion"],
  ["contrast", "Stronger contrast"],
  ["reading", "Larger text"],
] as const;
function apply(key: string, value: boolean) {
  document.documentElement.dataset[key] = value ? "yes" : "no";
}
document.documentElement.dataset.theme =
  localStorage.getItem("twiggy-theme") === "dark" ? "dark" : "light";
for (const [key] of options)
  apply(key, localStorage.getItem("twiggy-" + key) === "yes");

function Setting({ name, label }: { name: string; label: string }) {
  const [on, change] = useState(
    document.documentElement.dataset[name] === "yes",
  );
  return (
    <label>
      <input
        type="checkbox"
        checked={on}
        onChange={() => {
          change(!on);
          apply(name, !on);
          localStorage.setItem("twiggy-" + name, !on ? "yes" : "no");
        }}
      />
      {label}
    </label>
  );
}
export function Comfort() {
  return (
    <details className="comfort">
      <summary>Reading & motion</summary>
      {options.map(([name, label]) => (
        <Setting key={name} name={name} label={label} />
      ))}
      <small>Saved on this device</small>
    </details>
  );
}
