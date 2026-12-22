import { useEffect, useRef, useState } from "react";
import { Mic, Volume2, Square } from "lucide-react";
import { command } from "./commands";

import { dictate, type Recognition } from "./dictation";
type SpeechWindow = {
  SpeechRecognition?: new () => Recognition;
  webkitSpeechRecognition?: new () => Recognition;
};
const speech = window as SpeechWindow;
const Recognizer = speech.SpeechRecognition || speech.webkitSpeechRecognition;
type Props = {
  active: boolean;
  busy: boolean;
  reply: string;
  stage: Parameters<typeof command>[2];
  turn: number;
  send: (s: string, spoken: string) => void;
  draft: (s: string) => void;
  menu: (veg?: boolean) => void;
  orders: () => void;
  cart: () => void;
};
function animate(mode: string) {
  window.dispatchEvent(new CustomEvent("genie:voice", { detail: mode }));
}
export function Voice(props: Props) {
  const [lang, language] = useState("en-IN");
  const [auto, setAuto] = useState(false);
  const [mode, setMode] = useState("");
  const [notice, show] = useState("");
  const mic = useRef<ReturnType<typeof dictate> | null>(null);
  const [caption, transcribe] = useState("");
  const captionBox = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const box = captionBox.current;
    if (box) box.scrollTop = box.scrollHeight;
  }, [caption]);
  const enabled = useRef(false),
    last = useRef(props.turn);
  const fresh = useRef(props);
  fresh.current = props;
  const generation = useRef(0);
  function change(value: string) {
    setMode(value);
    animate(value);
  }
  function stop() {
    generation.current++;
    enabled.current = false;
    setAuto(false);
    mic.current?.cancel();
    transcribe("");
    mic.current = null;
    window.speechSynthesis?.cancel();
    change("");
  }
  function say(value: string) {
    if (!value || !window.speechSynthesis) {
      if (enabled.current) listen();
      else stop();
      return;
    }
    const gen = ++generation.current;
    window.speechSynthesis.cancel();
    const u = new SpeechSynthesisUtterance(value);
    u.lang = /[ऀ-ॿ]/.test(value) ? "hi-IN" : lang;
    change("speak");
    u.onend = () => {
      if (gen === generation.current) {
        change("");
        if (enabled.current) listen();
      }
    };
    u.onerror = () => {
      if (gen === generation.current) {
        if (enabled.current) listen();
        else stop();
      }
    };
    window.speechSynthesis.speak(u);
  }
  function listen() {
    if (
      !Recognizer ||
      mic.current ||
      !fresh.current.active ||
      fresh.current.busy ||
      document.hidden ||
      document.querySelector("dialog[open]")
    ) {
      stop();
      return;
    }
    const gen = ++generation.current;
    show("");
    transcribe("");
    change("listen");
    const session = dictate({
      Recognizer,
      lang,
      update: transcribe,
      fail: (text, note) => {
        if (gen !== generation.current) return;
        stop();
        if (text) fresh.current.draft(text);
        show(note);
      },
      finish: (transcript, confidence) => {
        if (gen !== generation.current) return;
        const p = fresh.current;
        if (
          p.busy ||
          !p.active ||
          document.hidden ||
          document.querySelector("dialog[open]")
        ) {
          stop();
          return;
        }
        transcribe("");
        const result = command(transcript, confidence, p.stage);
        mic.current = null;
        change("");
        if (result.action === "repeat") {
          say(p.reply);
          return;
        }
        if (result.action === "send" && result.value) {
          p.send(result.value, transcript);
          return;
        }
        stop();
        switch (result.action) {
          case "check":
            p.draft(transcript);
            show("Please check what I heard. Use the buttons to confirm.");
            break;
          case "cart":
            p.cart();
            break;
          case "orders":
            p.orders();
            break;
          case "close":
          case "menu":
          case "veg":
            p.menu(result.action === "veg");
            break;
        }
      },
    });
    if (gen === generation.current) mic.current = session;
  }
  useEffect(() => {
    if (!props.active || (mic.current && props.turn !== last.current)) stop();
    if (props.busy && mic.current) stop();
    if (!props.busy && props.turn !== last.current) {
      last.current = props.turn;
      if (enabled.current && !props.busy) say(props.reply);
    }
  }, [props.active, props.busy, props.turn]);
  useEffect(() => {
    function hide() {
      if (document.hidden) stop();
    }
    function interrupt(e: KeyboardEvent) {
      if (e.key === "Escape") stop();
    }
    document.addEventListener("visibilitychange", hide);
    document.addEventListener("keydown", interrupt);
    const observer = new MutationObserver(() => {
      if (document.querySelector("dialog[open]")) stop();
    });
    observer.observe(document.body, {
      subtree: true,
      attributes: true,
      attributeFilter: ["open"],
    });
    return () => {
      observer.disconnect();
      document.removeEventListener("visibilitychange", hide);
      document.removeEventListener("keydown", interrupt);
      stop();
    };
  }, []);
  const hint =
    props.stage === "placement"
      ? "Place order"
      : props.stage === "approval"
        ? "Approve amount"
        : props.stage === "shopping"
          ? "Review my order"
          : "Show me the menu";
  return (
    <div className="voice">
      {mode === "listen" && caption && (
        <div
          ref={captionBox}
          className="liveWords"
          aria-label="Live transcript"
        >
          {caption}
        </div>
      )}
      {mode === "listen" && caption && (
        <button className="voiceDone" onClick={() => mic.current?.done()}>
          Done speaking
        </button>
      )}
      {Recognizer && (
        <select
          disabled={!!mode || auto}
          aria-label="Voice language"
          value={lang}
          onChange={(e) => language(e.target.value)}
        >
          <option value="en-IN">English</option>
          <option value="hi-IN">हिन्दी</option>
        </select>
      )}
      {mode || auto ? (
        <button onClick={stop}>
          <Square size={14} /> Stop voice
        </button>
      ) : (
        <>
          {Recognizer && (
            <>
              <button disabled={props.busy} onClick={listen}>
                <Mic size={16} />
                Speak
              </button>
              {window.speechSynthesis && (
                <button
                  disabled={props.busy}
                  onClick={() => {
                    enabled.current = true;
                    setAuto(true);
                    listen();
                  }}
                >
                  Hands-free
                </button>
              )}
            </>
          )}
          {props.reply && window.speechSynthesis && (
            <button disabled={props.busy} onClick={() => say(props.reply)}>
              <Volume2 size={16} />
              Listen
            </button>
          )}
        </>
      )}
      <span role="status">
        {notice ||
          (mode === "listen"
            ? "Listening…"
            : mode === "speak"
              ? "Reading aloud…"
              : auto
                ? "Voice on"
                : "")}
      </span>
      {Recognizer && !caption && (
        <span className="hint">
          Say “{hint}”
          {mode === "listen" && (
            <i className="levels" aria-hidden="true">
              {[1, 2, 3, 4, 5, 6, 7].map((n) => (
                <i key={n} style={{ animationDelay: n * 0.13 + "s" }} />
              ))}
            </i>
          )}
        </span>
      )}
    </div>
  );
}
