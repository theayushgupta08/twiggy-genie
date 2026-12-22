import { useState, useSyncExternalStore } from "react";
const options = [
  ["reading", "Larger text", "Makes words bigger across the app"],
  ["contrast", "Stronger colours", "Darker text and clearer outlines"],
  ["motion", "Fewer animations", "Stops most movement on screen"],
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
for (const key of ["reading", "contrast", "motion", "details"])
  apply(key, localStorage.getItem("twiggy-" + key) === "yes");

function Setting({
  name,
  label,
  about,
}: {
  name: string;
  label: string;
  about: string;
}) {
  const [on, change] = useState(
    document.documentElement.dataset[name] === "yes",
  );
  return (
    <label className="switchRow">
      <span>
        <b>{label}</b>
        <small id={"about-" + name}>{about}</small>
      </span>
      <input
        type="checkbox"
        role="switch"
        aria-label={label}
        aria-describedby={"about-" + name}
        checked={on}
        onChange={() => {
          change(!on);
          apply(name, !on);
          localStorage.setItem("twiggy-" + name, !on ? "yes" : "no");
        }}
      />
    </label>
  );
}
export function Comfort() {
  return (
    <section className="comfort" aria-labelledby="comfort-title">
      <h3 id="comfort-title">Make it easier to see</h3>
      {options.map(([name, label, about]) => (
        <Setting key={name} name={name} label={label} about={about} />
      ))}
    </section>
  );
}
/** For reviewers and developers, so it lives on the developer page. */
export function TechnicalDetails() {
  return (
    <Setting
      name="details"
      label="Technical details in chat"
      about="Shows tool names, inputs, timing and the model on this device"
    />
  );
}
