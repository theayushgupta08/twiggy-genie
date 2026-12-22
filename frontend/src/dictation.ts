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
type Options = {
  Recognizer: new () => Recognition;
  lang: string;
  onSpeech?: () => void;
  update: (value: string) => void;
  finish: (value: string, confidence: number) => void;
  fail: (value: string, notice: string) => void;
};
export function dictate({
  Recognizer,
  lang,
  update,
  finish,
  fail,
  onSpeech,
}: Options) {
  let active: Recognition | undefined;
  let closed = false,
    draining = false,
    emptyEnds = 0;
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
  function fallback(notice: string) {
    if (closed) return;
    cancel();
    fail(text(), notice);
  }
  function submit() {
    if (closed) return;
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
        30000,
      );
    };
    mic.onresult = ({ results }) => {
      if (active !== mic) return;
      const parts = Array.from(results).filter((r) => r[0]?.transcript.trim());
      session = parts.map((r) => r[0].transcript.trim()).join(" ");
      provisional = parts.some((r) => r.isFinal === false);
      confidence = Math.min(1, ...parts.map((r) => r[0].confidence || 0));
      if (session) onSpeech?.();
      update(text());
      if (draining) {
        if (!provisional && session) submit();
        return;
      }
      if (!text())
        schedule(
          () => fallback("I didn’t catch that. Try speaking again."),
          20000,
        );
      else if (provisional) schedule(done, 3500);
      else waitForPause();
    };
    mic.onerror = ({ error }) => {
      if (active !== mic) return;
      if (error === "no-speech") return; // onend will reconnect if needed.
      fallback(
        error === "not-allowed" || error === "service-not-allowed"
          ? "Allow microphone access in your browser to speak."
          : "Voice was interrupted. Check your message or try again.",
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
      } else if (++emptyEnds > 3) {
        if (!saved) fallback("I didn’t hear anything. Tap Speak to try again.");
        return;
      }
      restart = setTimeout(start, 150);
    };
    try {
      mic.start();
    } catch {
      fallback("Microphone unavailable. Type instead.");
    }
  }
  schedule(
    () => fallback("I didn’t hear anything. Tap Speak to try again."),
    30000,
  );
  start();
  return { cancel, done };
}
