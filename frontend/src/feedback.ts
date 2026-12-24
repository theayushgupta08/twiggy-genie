// Only authored copy can reach the screen. Never render arbitrary response bodies.
export class Notice extends Error {}
export function friendly(error: unknown, fallback: string) {
  return error instanceof Notice
    ? error.message
    : navigator.onLine
      ? fallback
      : "You’re offline. Reconnect to continue.";
}
export function explain(status: number, detail: unknown, fallback: string) {
  if (status === 401) return "Sign in again to continue.";
  if (status === 429) return "Please wait a minute and try again.";
  if (status >= 500) return "Something went wrong. Please try again shortly.";
  if (typeof detail !== "string") return fallback;
  if (/^Cart exceeds the explicit ₹\d+ limit\.$/.test(detail))
    return "That would go over your spending limit.";
  if (detail.startsWith("Menus do not label a saved allergy:"))
    return "Your profile has an allergy our menus don’t label, so no dish can be checked. Edit it in Profile.";
  const messages = new Map([
    [
      "Clear your cart before switching restaurants.",
      "Your cart has food from another restaurant. Keep it or clear it before switching.",
    ],
    [
      "This restaurant is closed.",
      "This restaurant has closed. Choose another one.",
    ],
    [
      "A dish conflicts with your diet.",
      "This dish doesn’t match your dietary preferences.",
    ],
    [
      "A dish contains a saved allergen.",
      "This dish contains an ingredient you avoid.",
    ],
    [
      "Allergen information is incomplete for your profile.",
      "I couldn’t check all the ingredients, so I left this dish out.",
    ],
    [
      "Choose a restaurant in your delivery city or update your profile.",
      "Choose food in your delivery city or change it in Profile.",
    ],
    [
      "Invalid or expired review. Preview the cart again.",
      "Your order needs a fresh review. Please check the cart again.",
    ],
    ["Limit of 99 per dish.", "Choose up to 99 portions of a dish."],
  ]);
  return messages.get(detail) ?? fallback;
}
