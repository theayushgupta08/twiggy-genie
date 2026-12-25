import { useEffect, useState } from "react";

const lines = {
  en: [
    "Musing",
    "Reading the menus",
    "Simmering ideas",
    "Checking the kitchens",
    "Weighing the spice",
    "Tasting the options",
    "Proposing",
    "Plating up",
  ],
  hi: [
    "सोच रहा हूँ",
    "मेनू देख रहा हूँ",
    "आइडिया पका रहा हूँ",
    "रसोई में पूछ रहा हूँ",
    "मसाला तौल रहा हूँ",
    "विकल्प चख रहा हूँ",
    "सुझाव बना रहा हूँ",
    "थाली सजा रहा हूँ",
  ],
};
/** Changing words while Genie works. Screen readers hear one steady message. */
export function Thinking({ message }: { message: string }) {
  const said = /[\u0900-\u097f]/.test(message) ? lines.hi : lines.en;
  const [at, move] = useState(() => Math.floor(Math.random() * said.length));
  useEffect(() => {
    const timer = setInterval(() => move((n) => n + 1), 1400);
    return () => clearInterval(timer);
  }, []);
  return (
    <span className="musing">
      <span className="unseen">Genie is working on it</span>
      <span aria-hidden="true" key={at}>
        {said[at % said.length]}
        <i>…</i>
      </span>
    </span>
  );
}
