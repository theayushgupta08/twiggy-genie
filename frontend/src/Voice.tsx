import { useEffect, useRef, useState } from "react";
import { AudioLines, ArrowUp, Mic, Square } from "lucide-react";
import { heardItself, overlapsReply, someoneElse } from "./echo";
import { command } from "./commands";
import { pickVoice, spoken } from "./speech";

import { dictate, type Recognition } from "./dictation";
type SpeechWindow = {
  SpeechRecognition?: new () => Recognition;
  webkitSpeechRecognition?: new () => Recognition;
};
const speech = window as SpeechWindow;
const Recognizer = speech.SpeechRecognition || speech.webkitSpeechRecognition;
type Props = {
  text: string;
  language?: "en" | "hi" | "mixed";
  submit: () => void;
  active: boolean;
  busy: boolean;
  reply: string;
  stage: Parameters<typeof command>[2];
  names: string[];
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
  const lang =
    props.language === "hi" ||
    (!props.language && navigator.language.startsWith("hi"))
      ? "hi-IN"
      : "en-IN";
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
  const released = useRef(0);
  function release() {
    if (mic.current) released.current = Date.now();
    mic.current?.cancel();
    mic.current = null;
  }
  const reading = useRef<SpeechSynthesisUtterance | null>(null);
  const interrupted = useRef("");
  // Everything read in this reply, so an echo of any part is recognized.
  const aloud = useRef("");
  function cutIn() {
    const reply = reading.current;
    if (!reply || !enabled.current) return;
    // Invalidate both playback callbacks before cancel(), which may fire
    // onerror synchronously. Keep the recognizer that heard the first word.
    reading.current = null;
    interrupted.current = aloud.current;
    change("listen");
    window.speechSynthesis.cancel();
    if (!mic.current) listen();
  }
  function change(value: string) {
    setMode(value);
    animate(value);
  }
  function stop() {
    generation.current++;
    reading.current = null;
    interrupted.current = "";
    enabled.current = false;
    setAuto(false);
    release();
    transcribe("");
    window.speechSynthesis?.cancel();
    change("");
  }
  function say(value: string) {
    if (!value || !window.speechSynthesis) {
      if (enabled.current) listen();
      else stop();
      return;
    }
    reading.current = null;
    window.speechSynthesis.cancel();
    // One sentence at a time gives natural pauses and avoids the cutoff some
    // browsers apply to long passages.
    const lines = spoken(value);
    const locale = /[ऀ-ॿ]/.test(value) ? "hi-IN" : lang;
    const voice = pickVoice(window.speechSynthesis.getVoices?.() ?? [], locale);
    const queue = lines.map((line) => {
      const u = new SpeechSynthesisUtterance(line);
      u.lang = voice?.lang.replace("_", "-") ?? locale;
      if (voice) u.voice = voice;
      return u;
    });
    if (!queue.length) {
      if (enabled.current) listen();
      else stop();
      return;
    }
    aloud.current = lines.join(" ");
    interrupted.current = "";
    function finished() {
      reading.current = null;
      if (!enabled.current) return change("");
      // Start a clean transcript, or the end of this reply would be joined to
      // the person's next sentence and rejected as an echo.
      generation.current++;
      release();
      listen();
    }
    queue.forEach((u, i) => {
      u.onend = () => {
        if (reading.current !== u) return;
        const next = queue[i + 1];
        if (!next) return finished();
        reading.current = next;
        window.speechSynthesis.speak(next);
      };
      u.onerror = () => {
        if (reading.current === u) finished();
      };
    });
    reading.current = queue[0];
    change("speak");
    // Only Hands-free grants permission to keep the mic on during a reply.
    if (enabled.current) listen();
    if (reading.current === queue[0]) window.speechSynthesis.speak(queue[0]);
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
    if (!reading.current) change("listen");
    const session = dictate({
      Recognizer,
      lang,
      conversation: enabled.current,
      playing: () => !!reading.current,
      wait: Math.max(0, released.current + 300 - Date.now()),
      update: (text) => {
        // The microphone also hears the reply. Stop only for someone else.
        if (reading.current) {
          if (!someoneElse(text, aloud.current)) return;
          cutIn();
        }
        transcribe(text);
      },
      fail: (text, note) => {
        if (gen !== generation.current) return;
        if (reading.current && (!text || overlapsReply(text, aloud.current))) {
          // Some phones cannot play and record at once, and an unclear echo is
          // not a draft. Listening starts again when the reply ends.
          generation.current++;
          mic.current = null;
          return;
        }
        stop();
        if (text) fresh.current.draft(text);
        show(note);
      },
      finish: (transcript, confidence) => {
        if (gen !== generation.current) return;
        released.current = Date.now();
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
        const echo = heardItself(
          transcript,
          reading.current ? aloud.current : interrupted.current,
          p.stage === "approval" || p.stage === "placement",
          p.names,
        );
        interrupted.current = "";
        if (echo) {
          mic.current = null;
          listen();
          if (!reading.current)
            show("I didn't catch that. Please say it again.");
          return;
        }
        if (reading.current) {
          reading.current = null;
          window.speechSynthesis.cancel();
        }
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
    if (
      !props.active ||
      ((mic.current || reading.current) && props.turn !== last.current)
    )
      stop();
    if (props.busy && (mic.current || reading.current)) stop();
    if (!props.busy && props.turn !== last.current) {
      last.current = props.turn;
      if (enabled.current && !props.busy) say(props.reply);
    }
  }, [props.active, props.busy, props.turn]);
  useEffect(() => {
    // Browsers load voices on first request, so ask before one is needed.
    window.speechSynthesis?.getVoices?.();
    function hide() {
      if (document.hidden) stop();
    }
    function interrupt(e: KeyboardEvent) {
      if (e.key === "Escape") stop();
    }
    function read(e: Event) {
      const value = (e as CustomEvent<string>).detail;
      if (value) say(value);
      else stop();
    }
    window.addEventListener("genie:read", read);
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
      window.removeEventListener("genie:read", read);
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
        : props.stage === "switch"
          ? "Keep my order"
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
      {auto && mode === "speak" && (
        <button className="voiceDone" onClick={cutIn}>
          <Mic size={15} />
          Interrupt
        </button>
      )}
      {(mode || auto) && (
        <button onClick={stop}>
          <Square size={14} /> {auto ? "End Table Talk" : "Stop voice"}
        </button>
      )}
      <span role="status">
        {notice ||
          (mode === "listen"
            ? "Listening…"
            : mode === "speak"
              ? auto
                ? "Speak to interrupt"
                : "Reading aloud…"
              : auto
                ? "Table Talk is on"
                : "")}
      </span>
      {Recognizer && !caption && mode === "listen" && (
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
      <form
        className="composer"
        onSubmit={(e) => {
          e.preventDefault();
          if (props.text.trim()) props.submit();
        }}
      >
        <input
          value={props.text}
          maxLength={1000}
          aria-label="Message Genie"
          placeholder="Ask Genie for a dish…"
          onChange={(e) => {
            if (mode || auto) stop();
            show("");
            props.draft(e.target.value);
          }}
        />
        {Recognizer && !mode && !auto && (
          <button
            type="button"
            title="Speak"
            aria-label="Speak"
            disabled={props.busy}
            onClick={listen}
          >
            <Mic size={20} />
          </button>
        )}
        {props.text.trim() ? (
          <button
            type="submit"
            disabled={props.busy}
            aria-label="Send message"
            title="Send message"
          >
            <ArrowUp size={22} />
          </button>
        ) : (
          Recognizer &&
          window.speechSynthesis &&
          !mode &&
          !auto && (
            <button
              type="button"
              className="tableTalk"
              title="Table Talk: a spoken conversation with Genie"
              aria-label="Table Talk"
              disabled={props.busy}
              onClick={() => {
                enabled.current = true;
                setAuto(true);
                listen();
              }}
            >
              <AudioLines size={21} /> <span>Table Talk</span>
            </button>
          )
        )}
      </form>
    </div>
  );
}
