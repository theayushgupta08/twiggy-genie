import { expect, test } from "vitest";
import { pickVoice, spoken } from "./speech";

const voice = (name: string, lang: string, localService = true) => ({
  name,
  lang,
  localService,
  default: false,
});

test("a review is read as sentences without symbols", () => {
  expect(
    spoken(
      "Sweet Corner 85\n2 × Masala Dosa (Large), 1 × Idli · ₹1,272 · 19 min\nPlace this order? Reply yes or no.",
    ),
  ).toEqual([
    "Sweet Corner 85.",
    "2 Masala Dosa, Large, 1 Idli, 1,272 rupees, 19 minutes.",
    "Place this order?",
    "Reply yes or no.",
  ]);
});
test("amounts keep their digits and following punctuation", () => {
  expect(
    spoken("This exceeds ₹2,000. Approve this amount separately?"),
  ).toEqual(["This exceeds 2,000 rupees.", "Approve this amount separately?"]);
  expect(spoken("Above your ₹500, sorry · rated 4.5")).toEqual([
    "Above your 500 rupees, sorry, rated 4.5.",
  ]);
});
test("Hindi replies use Hindi units and stops", () => {
  expect(spoken("कार्ट · ₹272 · 19 min")).toEqual(["कार्ट, 272 रुपये, 19 मिनट।"]);
  expect(spoken("")).toEqual([]);
});
test("natural and Indian voices win over basic ones", () => {
  const basic = voice("Microsoft Heera Desktop", "en-IN");
  const natural = voice("Microsoft Neerja Online (Natural)", "en-IN", false);
  const british = voice("Google UK English Female", "en-GB", false);
  const hindi = voice("Google हिन्दी", "hi-IN", false);
  const novelty = voice("Zarvox", "en-US");
  const all = [novelty, basic, british, hindi, natural];
  expect(pickVoice(all, "en-IN")).toBe(natural);
  expect(pickVoice([novelty, basic, british], "en-IN")).toBe(british);
  expect(pickVoice(all, "hi-IN")).toBe(hindi);
  expect(
    pickVoice([voice("English India", "en_IN"), novelty], "en-IN")?.name,
  ).toBe("English India");
  expect(pickVoice([basic], "hi-IN")).toBeUndefined();
});
