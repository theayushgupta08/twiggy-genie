import { test, expect } from "vitest";
import { command } from "./commands";
test("spoken approvals require explicit intent, confidence and the correct question", () => {
  for (const stage of ["placement", "approval"] as const) {
    for (const msg of ["yes", "हाँ", "haan", "confirm"])
      expect(command(msg, 1, stage).action).toBe("check");
  }
  expect(command("place order", 0.6, "placement").action).toBe("check");
  expect(command("place order", 1, "approval").action).toBe("check");
  expect(command("ऑर्डर कर दो", 0.92, "placement").value).toBe("yes");
  expect(command("approve amount", 0.95, "approval").value).toBe("yes");
  expect(command("dusra add karo", 0.9, "search").value).toBe("Add option 2");
});
test("Hindi commands work with either spelling and with English words", () => {
  for (const said of ["ऑर्डर कर दो", "प्लेस ऑर्डर", "ऑर्डर कर दीजिए।"])
    expect(command(said, 0.92, "placement").value).toBe("yes");
  for (const said of ["राशि मंज़ूर है", "राशि मंजूर है"])
    expect(command(said, 0.92, "approval").value).toBe("yes");
  expect(command("नहीं", 0.9, "placement").value).toBe("no");
  for (const said of ["पहला जोड़ो", "पहला जोडो"])
    expect(command(said, 0.9, "search").value).toBe("Add option 1");
  expect(command("रिव्यू माय ऑर्डर", 0.9, "shopping").value).toBe(
    "review my order",
  );
  expect(command("कार्ट दिखाओ", 0.9, "search").action).toBe("cart");
});
test("an unsure dish name is sent, an unsure decision is not", () => {
  expect(command("दो समोसे चाहिए", 0.5, "search")).toEqual({
    action: "send",
    value: "दो समोसे चाहिए",
  });
  for (const stage of ["placement", "approval", "switch"] as const)
    expect(command("place order", 0.5, stage).action).toBe("check");
});
