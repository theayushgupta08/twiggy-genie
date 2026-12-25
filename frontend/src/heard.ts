/** What the speech engine writes for "cart". It means a payment card only beside these. */
const paying = /\b(credit|debit|gift|visa|atm|pay|payment|paying)\b/i;
const payingHindi = /क्रेडिट|डेबिट|पेमेंट/;
/**
 * Correct "card" to "cart" in what was heard, so the words on screen are the words
 * that were said. Nothing here can turn a reply into a yes.
 */
export function mend(text: string) {
  if (paying.test(text) || payingHindi.test(text)) return text;
  return text
    .replace(/\b(c|C)ards?\b|\bkart\b/g, (_, c) => (c || "c") + "art")
    .replace(
      /\b(clear|empty|show|open|view|check)((?: me)?(?: my| the)?) (?:cat|car|court|cut|kat|guard)$/i,
      "$1$2 cart",
    )
    .replace(
      /\b(in|into|to|from) (my|the) (?:cat|car|court|cut|kat|guard)\b/gi,
      "$1 $2 cart",
    )
    .replace(/(?:कार्ड|काड)(?![\u0900-\u097f])/g, "कार्ट");
}
