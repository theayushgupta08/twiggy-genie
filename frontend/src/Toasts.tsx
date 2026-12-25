import { CircleAlert, CircleCheck, Info, X } from "lucide-react";
import { useEffect, useRef, useState, useSyncExternalStore } from "react";
import { createPortal } from "react-dom";
import { dismiss, lasting, toasts, type Toast } from "./toasts";
import "./toasts.css";

const icons = { error: CircleAlert, done: CircleCheck, info: Info };
function Item({ toast }: { toast: Toast }) {
  const [held, hold] = useState(false);
  useEffect(() => {
    if (held) return;
    const timer = setTimeout(() => dismiss(toast.id), lasting(toast));
    return () => clearTimeout(timer);
  }, [held, toast]);
  const Icon = icons[toast.tone];
  return (
    <div
      className={"toast " + toast.tone}
      onPointerEnter={() => hold(true)}
      onPointerLeave={() => hold(false)}
      onFocus={() => hold(true)}
      onBlur={() => hold(false)}
    >
      <Icon size={20} aria-hidden="true" />
      <p role={toast.tone === "error" ? "alert" : "status"}>{toast.text}</p>
      {toast.action && (
        <button
          type="button"
          onClick={() => {
            dismiss(toast.id);
            toast.action!.run();
          }}
        >
          {toast.action.label}
        </button>
      )}
      <button
        type="button"
        className="dismiss"
        aria-label="Dismiss"
        onClick={() => dismiss(toast.id)}
      >
        <X size={18} />
      </button>
    </div>
  );
}
function Stack({ list }: { list: Toast[] }) {
  const ref = useRef<HTMLDivElement>(null);
  // The browser's top layer puts messages above dialogs and their backdrops.
  useEffect(() => ref.current?.showPopover?.(), []);
  return (
    <div className="toasts" ref={ref} popover="manual">
      {list.map((t) => (
        <Item key={t.id} toast={t} />
      ))}
    </div>
  );
}
const front = () =>
  [...document.querySelectorAll<HTMLElement>("dialog[open]")].at(-1) ??
  document.body;
export function Toasts() {
  const list = useSyncExternalStore(toasts.subscribe, toasts.read);
  const [host, move] = useState(front);
  const showing = list.length > 0;
  useEffect(() => {
    if (!showing) return;
    // Everything outside an open dialog is inert, so messages must live in it.
    const follow = () => move(front());
    follow();
    const watch = new MutationObserver(follow);
    watch.observe(document.body, {
      attributeFilter: ["open"],
      childList: true,
      subtree: true,
    });
    return () => watch.disconnect();
  }, [showing]);
  return showing
    ? createPortal(
        <Stack key={host === document.body ? "page" : "dialog"} list={list} />,
        host,
      )
    : null;
}
