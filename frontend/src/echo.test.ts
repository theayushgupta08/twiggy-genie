import { expect, test } from "vitest";
import { overlapsReply } from "./echo";
test("recognizes readback fragments without treating unrelated speech as echo", () => {
  const reply = "Would you like to add anything else?";
  expect(overlapsReply("ADD anything else.", reply)).toBe(true);
  expect(overlapsReply("like to add anything else yes", reply)).toBe(true);
  expect(overlapsReply("और कुछ जोड़ना है", "और कुछ जोड़ना है?")).toBe(true);
  expect(overlapsReply("make it two", reply)).toBe(false);
  expect(overlapsReply("make it two", "")).toBe(false);
});
