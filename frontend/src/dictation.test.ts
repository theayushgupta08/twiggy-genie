import { vi, test, expect, beforeEach, afterEach } from "vitest";
import {
  dictate,
  joined,
  pauseMs,
  quietMs,
  type Recognition,
} from "./dictation";
const part = (transcript: string, isFinal = true, confidence = 0.94) => ({
  0: { transcript, confidence },
  isFinal,
});
function harness(onSpeech?: () => void, more: { conversation?: boolean } = {}) {
  let current: Recognition;
  class Engine implements Recognition {
    lang = "";
    continuous = false;
    interimResults = false;
    onend!: Recognition["onend"];
    onspeechstart!: Recognition["onspeechstart"];
    onerror!: Recognition["onerror"];
    onresult!: Recognition["onresult"];
    start() {
      current = this;
    }
    stop = vi.fn();
    abort = vi.fn();
  }
  const finish = vi.fn(),
    fail = vi.fn(),
    update = vi.fn();
  const controls = dictate({
    Recognizer: Engine,
    ...more,
    onSpeech,
    lang: "en-IN",
    finish,
    fail,
    update,
  });
  return {
    ...controls,
    finish,
    fail,
    update,
    mic: () => current,
    emit: (...results: ReturnType<typeof part>[]) =>
      current.onresult({ results }),
  };
}
beforeEach(() => {
  vi.useFakeTimers();
});
afterEach(() => {
  vi.useRealTimers();
});
test("revises interim text and submits one full utterance after a pause", () => {
  const h = harness();
  expect(h.mic()).toMatchObject({ continuous: true, interimResults: true });
  h.emit(part("I", false));
  expect(h.update).toHaveBeenLastCalledWith("I");
  h.emit(part("I am"));
  vi.advanceTimersByTime(pauseMs - 100);
  h.mic().onspeechstart();
  vi.advanceTimersByTime(500);
  h.emit(part("I am"), part("ordering peas", false));
  expect(h.update).toHaveBeenLastCalledWith("I am ordering peas");
  vi.advanceTimersByTime(1900);
  expect(h.finish).not.toHaveBeenCalled();
  h.emit(part("I am"), part("ordering pizza"));
  vi.advanceTimersByTime(pauseMs);
  h.mic().onend();
  vi.runAllTimers();
  expect(h.finish).toHaveBeenCalledExactlyOnceWith("I am ordering pizza", 0.94);
});
test("reconnects across browser endpoints and keeps the weakest confidence", () => {
  const h = harness(),
    first = h.mic();
  h.emit(part("place", true, 0.4));
  first.onend();
  vi.advanceTimersByTime(200);
  expect(h.mic()).not.toBe(first);
  first.onresult({ results: [part("stale")] });
  h.emit(part("order"));
  h.done();
  vi.runAllTimers();
  expect(h.finish).toHaveBeenCalledExactlyOnceWith("place order", 0.4);
});
test("stop cancels delayed submission and reconnect", () => {
  const h = harness();
  h.emit(part("place order"));
  h.mic().onend();
  h.cancel();
  vi.runAllTimers();
  expect(h.finish).not.toHaveBeenCalled();
  expect(h.fail).not.toHaveBeenCalled();
});
test("unfinished voice commands remain drafts", () => {
  const h = harness();
  h.emit(part("place order", false));
  h.done();
  expect(h.mic().stop).toHaveBeenCalledOnce();
  h.mic().onend();
  vi.runAllTimers();
  expect(h.fail).toHaveBeenCalledWith("place order", expect.any(String), false);
  expect(h.finish).not.toHaveBeenCalled();
});
test("a final correction while finishing replaces the interim guess", () => {
  const h = harness();
  h.emit(part("order pizza", false));
  h.done();
  h.emit(part("order pizza without peanuts"));
  expect(h.finish).toHaveBeenCalledExactlyOnceWith(
    "order pizza without peanuts",
    0.94,
  );
});

test("does not send a sentence opening during a longer pause", () => {
  const h = harness();
  h.emit(part("I am"));
  vi.advanceTimersByTime(4000);
  expect(h.finish).not.toHaveBeenCalled();
  h.emit(part("I am"), part("looking for pizza"));
  vi.advanceTimersByTime(pauseMs);
  expect(h.finish).toHaveBeenCalledExactlyOnceWith(
    "I am looking for pizza",
    0.94,
  );
});

test("speech detection signals an interruption before the first words", () => {
  const speech = vi.fn();
  const h = harness(speech);
  h.mic().onspeechstart();
  expect(speech).toHaveBeenCalledOnce();
  expect(h.update).not.toHaveBeenCalled();
  h.emit(part("make", false));
  h.emit(part("make it two"));
  vi.advanceTimersByTime(pauseMs);
  expect(h.finish).toHaveBeenCalledExactlyOnceWith("make it two", 0.94);
});
test("an interim result can interrupt even without speechstart, stale events cannot", () => {
  const speech = vi.fn();
  const h = harness(speech);
  h.emit(part("wait", false));
  expect(speech).toHaveBeenCalledOnce();
  h.cancel();
  h.mic().onspeechstart();
  h.emit(part("late"));
  expect(speech).toHaveBeenCalledOnce();
});

test("a phone that ends quiet sessions early keeps listening", () => {
  const h = harness(undefined, { conversation: true });
  for (let i = 0; i < 12; i++) {
    h.mic().onerror({ error: "no-speech" });
    h.mic().onend();
    vi.advanceTimersByTime(1600);
  }
  expect(h.fail).not.toHaveBeenCalled();
  h.emit(part("spicy paneer"));
  vi.advanceTimersByTime(pauseMs);
  expect(h.finish).toHaveBeenCalledExactlyOnceWith("spicy paneer", 0.94);
});
test("a quiet conversation ends after its limit, not before", () => {
  const h = harness(undefined, { conversation: true });
  vi.advanceTimersByTime(quietMs.conversation - 10);
  expect(h.fail).not.toHaveBeenCalled();
  vi.advanceTimersByTime(20);
  expect(h.fail).toHaveBeenCalledOnce();
});
test("brief faults are retried, lasting ones and refusals are explained", () => {
  const h = harness();
  for (let i = 0; i < 3; i++) {
    h.mic().onerror({ error: "network" });
    h.mic().onend();
    vi.advanceTimersByTime(1600);
  }
  expect(h.fail).not.toHaveBeenCalled();
  h.mic().onerror({ error: "network" });
  expect(h.fail).toHaveBeenCalledWith(
    "",
    expect.stringContaining("Chrome"),
    true,
  );
  const denied = harness();
  denied.mic().onerror({ error: "not-allowed" });
  expect(denied.fail).toHaveBeenCalledOnce();
});
test("phones that repeat the sentence so far do not repeat it in the order", () => {
  expect(joined(["मुझे", "मुझे दो", "मुझे दो समोसे", "चाहिए"])).toBe(
    "मुझे दो समोसे चाहिए",
  );
  expect(joined(["one", "one more pizza"])).toBe("one more pizza");
  expect(joined(["add two", "samosas"])).toBe("add two samosas");
  const h = harness();
  h.emit(part("एक"), part("एक वड़ा"), part("एक वड़ा पाव"));
  vi.advanceTimersByTime(pauseMs);
  expect(h.finish).toHaveBeenCalledExactlyOnceWith("एक वड़ा पाव", 0.94);
});
test("unclear words in a conversation are sent with no confidence", () => {
  const h = harness(undefined, { conversation: true });
  h.emit(part("place order", false));
  h.mic().onend();
  vi.advanceTimersByTime(pauseMs);
  expect(h.finish).toHaveBeenCalledExactlyOnceWith("place order", 0);
});
