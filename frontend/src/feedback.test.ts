import { expect, test } from "vitest";
import { explain } from "./feedback";
test("keeps provider messages and validation internals private", () => {
  for (const status of [401, 403, 409, 422, 429, 500, 503]) {
    for (const detail of [
      "Traceback SUPABASE secret",
      [{ input: "secret" }],
      { message: "secret" },
    ])
      expect(explain(status, detail, "Check the cart")).not.toContain("secret");
  }
  expect(
    explain(
      409,
      "Menus do not label a saved allergy: mushroom. Change it in the profile.",
      "",
    ),
  ).toContain("Edit it in Profile");
  expect(explain(409, "A dish contains a saved allergen.", "")).toContain(
    "avoid",
  );
});
