// Read replies the way a person would say them, with the best voice the device has.
// Everything here is local: no speech service, key or model quota is used.
type VoiceLike = Pick<
  SpeechSynthesisVoice,
  "name" | "lang" | "localService" | "default"
>;
const novelty =
  /albert|bad news|bahh|bells|boing|bubbles|cellos|good news|jester|organ|superstar|trinoids|whisper|wobble|zarvox|fred|junior|ralph|kathy|eddy|flo|grandma|grandpa|reed|rocko|sandy|shelley/i;

/** Rank voices for a language. Undefined leaves the choice to the browser. */
export function pickVoice<V extends VoiceLike>(
  voices: V[],
  lang: string,
): V | undefined {
  const wanted = lang.toLowerCase();
  function score(v: V) {
    const locale = v.lang.replace("_", "-").toLowerCase();
    return (
      (/natural|neural|premium|enhanced|wavenet|siri/i.test(v.name) ? 40 : 0) +
      (locale === wanted ? 25 : 0) +
      (/google|network/i.test(v.name) ? 20 : 0) +
      (v.localService ? 0 : 10) +
      (v.default ? 1 : 0) -
      (/espeak|compact|desktop/i.test(v.name) ? 30 : 0) -
      (novelty.test(v.name) ? 60 : 0)
    );
  }
  return voices
    .filter(
      (v) => v.lang.toLowerCase().split(/[-_]/)[0] === wanted.split("-")[0],
    )
    .sort((a, b) => score(b) - score(a))[0];
}

/** Rewrite the on-screen shorthand (×, ₹, ·, min) as sentences to be spoken. */
export function spoken(text: string): string[] {
  const hindi = /[ऀ-ॿ]/.test(text);
  const say = hindi
    ? { rupee: "रुपये", rupees: "रुपये", minute: "मिनट", minutes: "मिनट" }
    : {
        rupee: "rupee",
        rupees: "rupees",
        minute: "minute",
        minutes: "minutes",
      };
  return text
    .split(/\n+/)
    .flatMap((line) =>
      line
        .replace(/₹\s?([\d,]+)/g, (_, n: string) => {
          const amount = n.replace(/,+$/, "");
          const rest = n.slice(amount.length);
          return `${amount} ${amount === "1" ? say.rupee : say.rupees}${rest}`;
        })
        .replace(
          /(\d+)\s*min\b/g,
          (_, n: string) => `${n} ${n === "1" ? say.minute : say.minutes}`,
        )
        .replace(/(\d+)\s*×\s*/g, "$1 ")
        .replace(/\s*\(([^)]*)\)/g, ", $1")
        .replace(/\s*[·•|]\s*/g, ", ")
        .replace(/[“”"*_`★→]/g, "")
        .replace(/\s+/g, " ")
        .split(/(?<=[.!?।])\s+/),
    )
    .map((s) => s.trim())
    .filter((s) => /[\p{L}\p{N}]/u.test(s))
    .map((s) => (/[.!?।]$/.test(s) ? s : s + (hindi ? "।" : ".")));
}
