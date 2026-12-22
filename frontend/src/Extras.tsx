import { explain } from "./feedback";
import { useEffect, useState, useRef } from "react";
import { Mic, Volume2 } from "lucide-react";

const headers = { "X-Twiggy": "web", "Content-Type": "application/json" };
export function Group({
  refresh,
  setSharing,
}: {
  refresh: () => void;
  setSharing: (v: boolean) => void;
}) {
  const [link, setLink] = useState(""),
    [notice, setNotice] = useState("");
  useEffect(() => {
    if (!link) return;
    setSharing(true);
    const timer = setTimeout(() => {
      setLink("");
      setNotice("Invite expired.");
    }, 3600000);
    return () => {
      clearTimeout(timer);
      setSharing(false);
    };
  }, [link, setSharing]);
  async function change(method: string) {
    try {
      const res = await fetch("/api/groups", { method, headers });
      if (!res.ok) throw Error();
      setLink(
        method === "POST"
          ? location.origin + "/#group=" + (await res.json()).invite
          : "",
      );
      setNotice(
        method === "POST"
          ? "Copy this one-hour link. Signed-in friends can add dishes. This cart refreshes automatically."
          : "Sharing stopped.",
      );
    } catch {
      setNotice("Could not update sharing. Please sign in and try again.");
    }
  }
  return (
    <details>
      <summary>Group order</summary>
      <button onClick={() => change("POST")}>Create new invite</button>
      <p role="status">{notice}</p>
      {link && (
        <input
          aria-label="Invite link"
          readOnly
          value={link}
          onFocus={(e) => e.target.select()}
          style={{ width: "100%" }}
        />
      )}
      {link && (
        <button
          onClick={() =>
            navigator.clipboard
              .writeText(link)
              .then(() =>
                setNotice("Link copied. Keep this tab open for live updates."),
              )
              .catch(() => setNotice("Select and copy the link above."))
          }
        >
          Copy invite
        </button>
      )}
      <button onClick={refresh}>Refresh shared cart</button>
      <button onClick={() => change("DELETE")}>Stop sharing</button>
    </details>
  );
}

export const invite = new URLSearchParams(location.hash.slice(1)).get("group");
export async function contribute(item_id: string) {
  try {
    const res = await fetch("/api/groups/items", {
      method: "POST",
      headers,
      body: JSON.stringify({ item_id, invite }),
    });
    if (res.ok) return "Added to the host’s cart.";
    if (res.status === 401) return "Sign in or use a demo account first.";
    return explain(
      res.status,
      (await res.json()).detail,
      "Check your invite, preferences and restaurant before trying again.",
    );
  } catch {
    return "Connection lost. Check with your host before trying again.";
  }
}

type Recognition = {
  lang: string;
  start(): void;
  abort(): void;
  onerror: () => void;
  onend: () => void;
  onresult: (event: { results: { transcript: string }[][] }) => void;
};
type VoiceWindow = {
  SpeechRecognition?: new () => Recognition;
  webkitSpeechRecognition?: new () => Recognition;
};
const speech = window as VoiceWindow;
const Recognizer = speech.SpeechRecognition || speech.webkitSpeechRecognition;
export function Voice({
  draft,
  reply,
}: {
  draft: (s: string) => void;
  reply: string;
}) {
  const mic = useRef<Recognition | null>(null);
  const [lang, setLang] = useState("en-IN"),
    [status, setStatus] = useState("");
  useEffect(
    () => () => {
      mic.current?.abort();
      window.speechSynthesis?.cancel();
    },
    [],
  );
  function listen() {
    if (!Recognizer || mic.current) return;
    const m = (mic.current = new Recognizer());
    m.lang = lang;
    m.onresult = (e) => {
      draft(e.results[0][0].transcript);
      setStatus("Review before sending.");
    };
    m.onerror = () => setStatus("Microphone unavailable.");
    m.onend = () => {
      mic.current = null;
      setStatus((s) => (s === "Listening…" ? "" : s));
    };
    try {
      m.start();
      setStatus("Listening…");
    } catch {
      m.onend();
    }
  }
  return (
    <div className="voice">
      {Recognizer && (
        <>
          <select
            value={lang}
            aria-label="Voice language"
            onChange={(e) => setLang(e.target.value)}
          >
            <option value="en-IN">English</option>
            <option value="hi-IN">हिन्दी</option>
          </select>
          <button onClick={listen} aria-label="Dictate a message">
            <Mic size={16} />
            Dictate
          </button>
        </>
      )}
      {reply && window.speechSynthesis && (
        <button
          onClick={() => {
            const u = new SpeechSynthesisUtterance(reply);
            u.lang = /[ऀ-ॿ]/.test(reply) ? "hi-IN" : lang;
            speechSynthesis.cancel();
            speechSynthesis.speak(u);
          }}
        >
          <Volume2 size={16} />
          Listen
        </button>
      )}
      <small role="status">{status}</small>
    </div>
  );
}
