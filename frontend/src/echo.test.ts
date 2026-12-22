import { expect, test } from "vitest";
import { heardItself, overlapsReply, someoneElse } from "./echo";
test("recognizes readback fragments without treating unrelated speech as echo", () => {
  const reply = "Would you like to add anything else?";
  expect(overlapsReply("ADD anything else.", reply)).toBe(true);
  expect(overlapsReply("like to add anything else yes", reply)).toBe(true);
  expect(overlapsReply("और कुछ जोड़ना है", "और कुछ जोड़ना है?")).toBe(true);
  expect(overlapsReply("make it two", reply)).toBe(false);
  expect(overlapsReply("make it two", "")).toBe(false);
});

const suggestion =
  "Jeera Rice at Spice Express 89, 272 rupees, 14 minutes. Choose a dish or say add it for the first option.";
test("invited replies and dish names are accepted after playback", () => {
  const names = ["Jeera Rice", "Kung Pao Chicken (Special)"];
  for (const said of ["add it", "Jeera rice", "add jeera rice", "option one"])
    expect(heardItself(said, suggestion, false, names)).toBe(false);
  expect(heardItself("choose a dish or say", suggestion, false, names)).toBe(
    true,
  );
  expect(
    heardItself("add it for the first option", suggestion, false, names),
  ).toBe(true);
});
test("an order confirmation keeps the strict rule", () => {
  expect(heardItself("yes", "Place this order? Reply yes or no.", true)).toBe(
    true,
  );
});
test("playback does not interrupt itself, a person does", () => {
  expect(someoneElse("jeera ri", suggestion)).toBe(false);
  expect(someoneElse("jeera rise at spice express", suggestion)).toBe(false);
  expect(someoneElse("make", suggestion)).toBe(true);
  expect(someoneElse("no I want pizza", suggestion)).toBe(true);
  expect(someoneElse("", suggestion)).toBe(false);
});
