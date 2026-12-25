// Each recognition event contains a snapshot of this browser session.
// Only carry text across sessions when the browser closes the stream early.
type Segment = {
  isFinal: boolean;
  0: { transcript: string; confidence: number };
};
export type Recognition = {
  lang: string;
  continuous: boolean;
  interimResults: boolean;
  start(): void;
  stop(): void;
  abort(): void;
  onresult: (e: { results: ArrayLike<Segment> }) => void;
  onerror: (e: { error: string }) => void;
  onspeechstart: () => void;
  onend: () => void;
};
export const pauseMs = 1800;
/** How long to keep listening to a quiet room. */
export const quietMs = { once: 30000, conversation: 90000 };
/** Problems that often clear when a phone's engine is started again. */
const passing: Record<string, string> = {
  aborted: "Another app may be using the microphone. Close it and try again.",
  "audio-capture": "No microphone is available. Check it and try again.",
  network:
    "This browser can’t reach its speech service. Try Chrome, or type your order.",
};
/** Some phones repeat the whole sentence so far in each part. Keep the longest. */
export function joined(parts: string[]) {
  return parts
    .reduce<string[]>((kept, part) => {
      const last = kept.at(-1)?.toLowerCase();
      const next = part.toLowerCase();
      if (last && (next === last || next.startsWith(last + " ")))
        return [...kept.slice(0, -1), part];
      return [...kept, part];
    }, [])
    .join(" ");
}
type Options = {
  Recognizer: new () => Recognition;
  lang: string;
  onSpeech?: () => void;
  /** A conversation waits longer and sends unclear words marked as unsure. */
  conversation?: boolean;
  /** Phones refuse a new session just after the last one was released. */
  wait?: number;
  update: (value: string) => void;
  finish: (value: string, confidence: number) => void;
  /** Broken means the microphone or browser failed, not a quiet speaker. */
  fail: (value: string, notice: string, broken: boolean) => void;
};
export function dictate({
  Recognizer,
  lang,
  update,
  finish,
  fail,
  onSpeech,
  conversation = false,
  wait = 0,
}: Options) {
  let active: Recognition | undefined;
  let closed = false,
    draining = false,
    emptyEnds = 0,
    failures = 0;
  let saved = "",
    session = "",
    provisional = false,
    uncertain = false;
  let previousConfidence = 1,
    confidence = 1;
  let timer: ReturnType<typeof setTimeout>,
    restart: ReturnType<typeof setTimeout>;
  const text = () => [saved, session].filter(Boolean).join(" ");
  function schedule(callback: () => void, ms: number) {
    clearTimeout(timer);
    timer = setTimeout(callback, ms);
  }
  function cancel() {
    closed = true;
    clearTimeout(timer);
    clearTimeout(restart);
    const old = active;
    active = undefined;
    old?.abort();
  }
  function fallback(notice: string, broken = false) {
    if (closed) return;
    cancel();
    fail(text(), notice, broken);
  }
  function submit() {
    if (closed) return;
    if (
      conversation &&
      text() &&
      (provisional || uncertain) &&
      text().length <= 1000
    ) {
      // The caller sees no confidence, so this can never approve an order.
      cancel();
      finish(text(), 0);
      return;
    }
    if (!text() || provisional || uncertain || text().length > 1000) {
      fallback(
        text().length > 1000
          ? "Please shorten your message before sending."
          : "Please check what I heard before sending.",
      );
      return;
    }
    cancel();
    finish(text(), Math.min(previousConfidence, confidence));
  }
  function waitForPause() {
    // Give a speaker who paused after a sentence opening time to continue.
    if (
      /^(?:i|i am|i['’]m|i want|i would like|i would like to|i want to|can i|can you|mujhe|मुझे)[ .,!…]*$/i.test(
        text(),
      )
    ) {
      schedule(
        () => fallback("Continue your thought or edit the draft."),
        8000,
      );
    } else schedule(submit, pauseMs);
  }
  function done() {
    if (closed || draining || !text()) return;
    if (!active || !provisional) {
      submit();
      return;
    }
    // Give the engine a chance to settle the last words. Never authorize
    // checkout from an interim guess, even if its confidence looks high.
    draining = true;
    schedule(submit, 1600);
    active.stop();
  }
  function start() {
    if (closed) return;
    const mic = new Recognizer();
    active = mic;
    mic.lang = lang;
    mic.continuous = true;
    mic.interimResults = true;
    mic.onspeechstart = () => {
      if (active !== mic || draining) return;
      onSpeech?.();
      schedule(
        () => fallback("I missed part of that. Please try again."),
        conversation ? quietMs.conversation : 30000,
      );
    };
    mic.onresult = ({ results }) => {
      if (active !== mic) return;
      const parts = Array.from(results).filter((r) => r[0]?.transcript.trim());
      session = joined(parts.map((r) => r[0].transcript.trim()));
      provisional = parts.some((r) => r.isFinal === false);
      confidence = Math.min(1, ...parts.map((r) => r[0].confidence || 0));
      if (session) {
        failures = 0;
        onSpeech?.();
      }
      update(text());
      if (draining) {
        if (!provisional && session) submit();
        return;
      }
      if (!text())
        schedule(
          () => fallback("I didn’t catch that. Try speaking again."),
          conversation ? quietMs.conversation : 20000,
        );
      else if (provisional) schedule(done, 3500);
      else waitForPause();
    };
    mic.onerror = ({ error }) => {
      if (active !== mic) return;
      if (error === "no-speech") return; // onend will reconnect if needed.
      // One dropped connection is normal on a phone. onend starts it again.
      if (error in passing && ++failures < 4) return;
      fallback(
        passing[error] ??
          (error === "not-allowed" || error === "service-not-allowed"
            ? "Allow microphone access in your browser to speak."
            : error === "language-not-supported"
              ? "This browser can’t listen in your language. Type your order instead."
              : "Voice was interrupted. Check your message or try again."),
        true,
      );
    };
    mic.onend = () => {
      if (active !== mic) return;
      active = undefined;
      if (draining) {
        submit();
        return;
      }
      if (session) {
        saved = text();
        session = "";
        previousConfidence = Math.min(previousConfidence, confidence);
        confidence = 1;
        uncertain ||= provisional;
        provisional = false;
        emptyEnds = 0;
        waitForPause();
      } else emptyEnds++;
      // Many phones end a quiet session within a second. Keep listening, a
      // little slower each time. The quiet timer decides when to give up.
      restart = setTimeout(start, Math.min(150 * 2 ** emptyEnds, 1500));
    };
    try {
      mic.start();
    } catch {
      active = undefined;
      if (++failures < 4) restart = setTimeout(start, 400);
      else fallback("Microphone unavailable. Type instead.", true);
    }
  }
  schedule(
    () =>
      fallback(
        conversation
          ? "It’s been quiet, so I stopped listening. Tap to talk again."
          : "I didn’t hear anything. Tap Speak to try again.",
      ),
    conversation ? quietMs.conversation : quietMs.once,
  );
  // Start at once when possible: some browsers require it to follow the tap.
  if (wait > 0) restart = setTimeout(start, wait);
  else start();
  return { cancel, done };
}
