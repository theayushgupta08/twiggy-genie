import { useEffect, useRef, useState } from "react";
import { flushSync } from "react-dom";
import { AudioLines, ArrowUp, Mic, Square } from "lucide-react";
import { leftover } from "./echo";
import { command } from "./commands";
import { mend } from "./heard";
import { pickVoice, spoken } from "./speech";

import { dictate, type Recognition } from "./dictation";
import {
  phrases,
  savedLanguage,
  saveLanguage,
  type VoiceLanguage,
} from "./voiceLanguage";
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
};
function animate(mode: string) {
  window.dispatchEvent(new CustomEvent("genie:voice", { detail: mode }));
}
/** The room can carry the end of a reply for this long after playback. */
const echoMs = 2500;
export function Voice(props: Props) {
  // Asked once, on first use. Guessing wrong turns every sentence into nonsense.
  const [chosen, choose] = useState(savedLanguage);
  const lang = chosen ?? "en-IN";
  const spokenIn = useRef<VoiceLanguage>(lang);
  spokenIn.current = lang;
  const [asking, ask] = useState<"" | "talk" | "once">("");
  const [auto, setAuto] = useState(false);
  const [mode, setMode] = useState("");
  const [notice, show] = useState("");
  const mic = useRef<ReturnType<typeof dictate> | null>(null);
  const [caption, transcribe] = useState("");
  const field = useRef<HTMLInputElement>(null);
  useEffect(() => {
    // Keep the newest words in view while someone speaks.
    if (caption && field.current)
      field.current.scrollLeft = field.current.scrollWidth;
  }, [caption]);
  /* A spoken message gets a spoken reply, also outside Table Talk. */
  const spokeLast = useRef(false);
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
  // The last thing read aloud, and when it ended.
  const aloud = useRef({ text: "", ended: 0 });
  /** Stop the reply and listen. The microphone is off until then. */
  function cutIn() {
    if (!reading.current || !enabled.current) return;
    // Forget the reply first: cancel() may call its onerror at once.
    reading.current = null;
    window.speechSynthesis.cancel();
    aloud.current.ended = Date.now();
    released.current = Date.now();
    listen();
  }
  function change(value: string) {
    setMode(value);
    animate(value);
  }
  function stop() {
    generation.current++;
    reading.current = null;
    spokeLast.current = false;
    enabled.current = false;
    setAuto(false);
    ask("");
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
    // Never listen while speaking, or Genie answers its own voice.
    generation.current++;
    release();
    transcribe("");
    // One sentence at a time gives natural pauses and avoids the cutoff some
    // browsers apply to long passages.
    const lines = spoken(value);
    const locale = /[ऀ-ॿ]/.test(value) ? "hi-IN" : "en-IN";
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
    aloud.current = { text: lines.join(" "), ended: 0 };
    function finished() {
      reading.current = null;
      if (!enabled.current) return change("");
      aloud.current.ended = Date.now();
      released.current = Date.now();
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
    window.speechSynthesis.speak(queue[0]);
  }
  /** The reply as it should be heard. An order needs its exact phrase. */
  function question() {
    const { reply, stage } = fresh.current;
    const { confirm } = phrases(spokenIn.current, stage);
    if (!confirm || !enabled.current) return reply;
    return (
      reply.replace(
        /\s*(Reply yes or no\.|हाँ या नहीं कहें।|Haan ya nahi boliye\.)\s*$/,
        "",
      ) +
      "\n" +
      confirm
    );
  }
  function begin(kind: "talk" | "once") {
    ask("");
    enabled.current = kind === "talk";
    setAuto(enabled.current);
    listen();
  }
  /** Tap once to start. The same button stops it. */
  function toggle(kind: "talk" | "once") {
    if (mode || auto) return stop();
    if (chosen) return begin(kind);
    show("");
    ask(asking === kind ? "" : kind);
  }
  function setLanguage(value: VoiceLanguage) {
    saveLanguage(value);
    // The next recognizer must start inside this tap, already in the new language.
    flushSync(() => choose(value));
    if (asking) return begin(asking);
    if (!mic.current) return;
    generation.current++;
    release();
    listen();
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
    let first = 0;
    const session = dictate({
      Recognizer,
      lang: spokenIn.current,
      conversation: enabled.current,
      // Let the room go quiet, and the phone let go of its speaker.
      wait: Math.max(0, released.current + 500 - Date.now()),
      update: (text) => {
        if (gen !== generation.current) return;
        first ||= Date.now();
        transcribe(mend(text));
      },
      fail: (text, note) => {
        if (gen !== generation.current) return;
        stop();
        if (text) fresh.current.draft(text);
        show(note);
      },
      finish: (words, confidence) => {
        const transcript = mend(words);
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
        if (
          first < aloud.current.ended + echoMs &&
          leftover(transcript, aloud.current.text, p.names)
        ) {
          mic.current = null;
          listen();
          return;
        }
        const result = command(transcript, confidence, p.stage);
        mic.current = null;
        change("");
        if (result.action === "repeat") {
          say(question());
          return;
        }
        if (result.action === "check" && enabled.current) {
          // Keep the conversation going. Only a clear phrase can place an order.
          const { confirm, unclear } = phrases(spokenIn.current, p.stage);
          if (confirm) say(confirm);
          else if (p.stage === "switch") say(unclear);
          else p.send(transcript, transcript);
          return;
        }
        if (result.action === "send" && result.value) {
          spokeLast.current = true;
          p.send(result.value, transcript);
          return;
        }
        if (
          result.action === "cart" ||
          result.action === "orders" ||
          (enabled.current &&
            (result.action === "menu" || result.action === "veg"))
        ) {
          // Genie answers these itself, so a spoken conversation carries on.
          spokeLast.current = true;
          const hindi = /[\u0900-\u097f]/.test(transcript);
          p.send(
            {
              cart: hindi ? "कार्ट दिखाओ" : "view cart",
              orders: hindi ? "मेरे ऑर्डर दिखाओ" : "my orders",
              menu: hindi ? "रेस्टोरेंट दिखाओ" : "show restaurants",
              veg: hindi ? "वेज खाना दिखाओ" : "suggest veg",
            }[result.action],
            transcript,
          );
          return;
        }
        stop();
        switch (result.action) {
          case "check":
            p.draft(transcript);
            show("Please check what I heard before sending.");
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
      if (enabled.current || spokeLast.current) {
        spokeLast.current = false;
        say(question());
      }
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
  const text = phrases(lang, props.stage);
  const hearing = mode === "listen";
  const status = hearing
    ? text.listening
    : mode === "speak"
      ? text.speaking
      : auto
        ? text.thinking
        : "";
  const typed = !!props.text.trim() && !mode && !auto;
  return (
    <div className="voice">
      {asking && (
        <div
          className="voiceAsk"
          role="group"
          aria-label="Which language will you speak?"
        >
          <span>आप किस भाषा में बोलेंगे? · Which language?</span>
          <button onClick={() => setLanguage("hi-IN")}>हिंदी / Hinglish</button>
          <button onClick={() => setLanguage("en-IN")}>English</button>
        </div>
      )}
      <span role="status" className={notice ? undefined : "unseen"}>
        {notice || status}
      </span>
      <form
        className={"composer" + (hearing ? " hearing" : "")}
        onSubmit={(e) => {
          e.preventDefault();
          if (hearing) mic.current?.done();
          else if (props.text.trim()) props.submit();
        }}
      >
        <input
          ref={field}
          value={hearing ? caption : mode || auto ? "" : props.text}
          maxLength={1000}
          aria-label="Message Genie"
          placeholder={status || "Ask Genie for a dish…"}
          onChange={(e) => {
            if (mode || auto) stop();
            show("");
            props.draft(e.target.value);
          }}
        />
        {Recognizer && !typed && mode !== "speak" && !caption && (
          <button
            type="button"
            className="voiceLanguage"
            title={
              lang === "hi-IN"
                ? "Listening language: Hindi. Tap for English."
                : "Listening language: English. Tap for Hindi."
            }
            aria-label={
              "Voice language: " + (lang === "hi-IN" ? "Hindi" : "English")
            }
            onClick={() => setLanguage(lang === "hi-IN" ? "en-IN" : "hi-IN")}
          >
            {lang === "hi-IN" ? "हिं" : "EN"}
          </button>
        )}
        {auto && mode === "speak" && (
          <button
            type="button"
            title="Interrupt and speak"
            aria-label="Interrupt"
            onClick={cutIn}
          >
            <Mic size={20} />
          </button>
        )}
        {(typed || (hearing && caption)) && (
          <button
            type="submit"
            className="sendNow"
            disabled={props.busy}
            aria-label="Send message"
            title="Send message"
          >
            <ArrowUp size={22} />
          </button>
        )}
        {Recognizer && !auto && (!typed || !!mode) && (
          <button
            type="button"
            title={mode ? "Stop" : "Speak"}
            aria-label={mode ? "Stop voice" : "Speak"}
            aria-pressed={!!mode}
            disabled={props.busy}
            onClick={() => toggle("once")}
          >
            {mode ? <Square size={16} /> : <Mic size={20} />}
          </button>
        )}
        {Recognizer && window.speechSynthesis && !typed && (!mode || auto) && (
          <button
            type="button"
            className="tableTalk"
            title={
              auto
                ? "End Table Talk"
                : "Table Talk: a spoken conversation with Genie"
            }
            aria-label="Table Talk"
            aria-pressed={auto}
            disabled={props.busy && !auto}
            onClick={() => toggle("talk")}
          >
            {auto ? <Square size={16} /> : <AudioLines size={21} />}{" "}
            <span>{auto ? "End" : "Table Talk"}</span>
          </button>
        )}
      </form>
    </div>
  );
}
