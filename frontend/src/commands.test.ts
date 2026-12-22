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
