import { useState, useSyncExternalStore } from "react";
const options = [
  ["motion", "Reduce motion"],
  ["contrast", "Stronger contrast"],
  ["reading", "Larger text"],
  ["details", "Technical details in chat"],
] as const;
const listeners = new Set<() => void>();
function apply(key: string, value: boolean) {
  document.documentElement.dataset[key] = value ? "yes" : "no";
  listeners.forEach((notify) => notify());
}
/** Tool names, inputs and the model, for reviewers. Off unless asked for. */
export const detailed = () =>
  useSyncExternalStore(
    (notify) => {
      listeners.add(notify);
      return () => listeners.delete(notify);
    },
    () => document.documentElement.dataset.details === "yes",
  );
const asked = new URLSearchParams(location.search).get("details");
if (asked) localStorage.setItem("twiggy-details", asked === "1" ? "yes" : "no");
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
      <summary>Display</summary>
      {options.map(([name, label]) => (
        <Setting key={name} name={name} label={label} />
      ))}
      <small>Saved on this device</small>
    </details>
  );
}
