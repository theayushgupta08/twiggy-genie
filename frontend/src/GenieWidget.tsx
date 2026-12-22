import { createElement, useEffect, useRef } from "react";

type Update = { shopping: boolean; pending: boolean; placed: boolean };
type Widget = HTMLElement & {
  reset: () => void;
  open: () => void;
  close: () => void;
};
type Props = {
  theme?: "dark" | "light";
  language?: "en" | "hi" | "hinglish";
  side?: "left" | "right";
  proxyPath?: string;
  onUpdate?: (event: Update) => void;
};
export function GenieWidget({
  theme,
  language,
  side,
  proxyPath,
  onUpdate,
}: Props) {
  const ref = useRef<Widget | null>(null);
  useEffect(() => {
    const target = ref.current;
    const handler = (event: Event) =>
      onUpdate?.((event as CustomEvent<Update>).detail);
    target?.addEventListener("twiggy-update", handler);
    return () => target?.removeEventListener("twiggy-update", handler);
  }, [onUpdate, proxyPath, language]);
  return createElement("twiggy-genie", {
    ref,
    key: [language, proxyPath].join(":"),
    theme,
    language,
    side,
    "proxy-path": proxyPath,
  });
}
