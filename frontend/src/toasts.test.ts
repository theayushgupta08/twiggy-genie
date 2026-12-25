import { beforeEach, expect, it, vi } from "vitest";
import { dismiss, lasting, toast, toasts } from "./toasts";

const texts = () => toasts.read().map((t) => t.text);
beforeEach(() => toasts.read().forEach((t) => dismiss(t.id)));
it("shows a repeated message once and restarts its clock", () => {
  const id = toast("Offline");
  const first = toasts.read()[0].shown;
  expect(toast("Offline")).toBe(id);
  expect(texts()).toEqual(["Offline"]);
  expect(toasts.read()[0].shown).toBeGreaterThan(first);
});
it("keeps the newest three", () => {
  for (const t of ["a", "b", "c", "d"]) toast(t, "info");
  expect(texts()).toEqual(["b", "c", "d"]);
});
it("drops an old error once something works", () => {
  toast("Couldn’t delete");
  toast("On the way", "info");
  toast("Chat deleted.", "done");
  expect(texts()).toEqual(["On the way", "Chat deleted."]);
});
it("tells listeners, and gives more time when there is a choice", () => {
  const heard = vi.fn();
  const stop = toasts.subscribe(heard);
  dismiss(toast("Hello", "info"));
  dismiss(-1);
  stop();
  toast("Later");
  expect(heard).toHaveBeenCalledTimes(2);
  const undo = { label: "Undo", run: () => {} };
  expect(lasting({ tone: "done", action: undo })).toBeGreaterThan(
    lasting({ tone: "done" }),
  );
});
