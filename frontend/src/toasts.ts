/** Short messages that appear above the page, one list for the whole app. */
export type Tone = "error" | "done" | "info";
type Action = { label: string; run: () => void };
export type Toast = {
  id: number;
  text: string;
  tone: Tone;
  action?: Action;
  /** Changes when the same message is shown again, to restart its clock. */
  shown: number;
};
let list: Toast[] = [];
let count = 0;
const listeners = new Set<() => void>();
function publish(next: Toast[]) {
  list = next;
  listeners.forEach((l) => l());
}
export const toasts = {
  read: () => list,
  subscribe(listener: () => void) {
    listeners.add(listener);
    return () => void listeners.delete(listener);
  },
};
export function dismiss(id?: number) {
  if (list.some((t) => t.id === id)) publish(list.filter((t) => t.id !== id));
}
export function toast(text: string, tone: Tone = "error", action?: Action) {
  const same = list.find((t) => t.text === text);
  const next = { id: same?.id ?? ++count, text, tone, action, shown: ++count };
  publish(
    same
      ? list.map((t) => (t === same ? next : t))
      : // Success makes an earlier error out of date.
        [...list.filter((t) => tone !== "done" || t.tone !== "error"), next]
          // Three at once is plenty on a phone.
          .slice(-3),
  );
  return next.id;
}
/** Long enough to read, and longer when there is something to act on. */
export function lasting({ tone, action }: Pick<Toast, "tone" | "action">) {
  return tone === "done" && !action ? 5000 : 10000;
}
