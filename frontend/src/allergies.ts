// The seven labels on Twiggy menus, with the names the API saves them under.
export const LABELLED: [string, string][] = [
  ["peanut", "Peanuts"],
  ["tree nuts", "Tree nuts"],
  ["milk", "Dairy"],
  ["wheat", "Gluten"],
  ["soy", "Soy"],
  ["egg", "Egg"],
  ["shellfish", "Shellfish"],
];
// Older profiles may hold these. The menu check understands them too.
const RELATED = new Set(["nuts", "cashew", "sesame"]);

/** Saved allergies without a tick box of their own. */
export const others = (saved: string[]) =>
  saved.filter((name) => !LABELLED.some(([known]) => known === name));

/** Saved allergies that block every dish, because no menu can clear them. */
export const unlabelled = (saved: string[]) =>
  others(saved).filter((name) => !RELATED.has(name));
