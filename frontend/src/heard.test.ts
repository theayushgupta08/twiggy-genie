import { expect, test } from "vitest";
import { mend } from "./heard";

test.each([
  ["show my card", "show my cart"],
  ["add dosa to my card", "add dosa to my cart"],
  ["Card", "Cart"],
  ["clear my cat", "clear my cart"],
  ["कार्ड में क्या है", "कार्ट में क्या है"],
  ["कार्ड खाली करो", "कार्ट खाली करो"],
])("%s is heard as %s", (said, meant) => expect(mend(said)).toBe(meant));

test.each(["pay with credit card", "debit card", "place order", "no", "yes"])(
  "%s stays as it was said",
  (said) => expect(mend(said)).toBe(said),
);
