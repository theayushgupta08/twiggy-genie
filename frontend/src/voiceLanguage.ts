// A browser's speech engine listens in one language at a time and cannot detect it.
// The Hindi engine also understands Hinglish, so people choose between two.
export type VoiceLanguage = "hi-IN" | "en-IN";
const key = "twiggy:voice";
export function savedLanguage(): VoiceLanguage | null {
  try {
    const value = localStorage.getItem(key);
    return value === "hi-IN" || value === "en-IN" ? value : null;
  } catch {
    return null;
  }
}
export function saveLanguage(value: VoiceLanguage) {
  try {
    localStorage.setItem(key, value);
  } catch {
    // Private windows can refuse storage. The choice then lasts for this visit.
  }
}
/** What to say at each step, in the language being listened for. */
export function phrases(lang: VoiceLanguage, stage: string) {
  const hindi = lang === "hi-IN";
  const say: Record<string, [string, string]> = {
    placement: ["ऑर्डर कर दो", "Place order"],
    approval: ["राशि मंजूर है", "Approve amount"],
  };
  const phrase = say[stage]?.[hindi ? 0 : 1];
  return {
    listening: phrase
      ? hindi
        ? `“${phrase}” या “नहीं” बोलिए`
        : `Say “${phrase}” or “No”`
      : hindi
        ? "बोलिए, Genie सुन रहा है…"
        : "Listening…",
    speaking: hindi ? "जवाब सुनिए…" : "Genie is speaking…",
    thinking: hindi ? "एक पल…" : "One moment…",
    confirm: phrase
      ? hindi
        ? `पक्का करने के लिए बोलिए, ${phrase}। रोकने के लिए बोलिए, नहीं।`
        : `To confirm, say: ${phrase}. To stop, say: no.`
      : "",
    unclear: hindi
      ? "ठीक से सुनाई नहीं दिया। फिर से बोलिए।"
      : "I didn’t catch that. Please say it again.",
  };
}
