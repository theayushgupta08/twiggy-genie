import { expect, test } from "vitest";
import { filterMenu, type Dish } from "./menu";
const dish: Dish = {
  id: "1",
  restaurant_id: "abc",
  city: "Delhi",
  photo: "curry",
  is_open: true,
  jain: false,
  name: "Naan",
  restaurant: "Clay Oven",
  price_inr: 299,
  diet: "Veg",
  allergens: ["Wheat"],
  prep_minutes: 8,
  cuisine: "Indian",
  restaurant_rating: 4,
  eta_minutes: 20,
};
test("matches restaurants and dishes", () => {
  expect(filterMenu([dish], " clay ", false, false)).toEqual([dish]);
  expect(filterMenu([dish], "NAAN", false, false)).toEqual([dish]);
});
test("finds words in any order, and by cuisine", () => {
  expect(filterMenu([dish], "oven  naan", false, false)).toEqual([dish]);
  expect(filterMenu([dish], "indian", false, false)).toEqual([dish]);
  expect(filterMenu([dish], "naan pizza", false, false)).toEqual([]);
});
test("combines vegetarian and strict price filters", () => {
  expect(
    filterMenu(
      [
        dish,
        { ...dish, price_inr: 300 },
        { ...dish, diet: "Egg" },
        { ...dish, diet: "Non-veg" },
      ],
      "",
      true,
      true,
    ),
  ).toEqual([dish]);
});
