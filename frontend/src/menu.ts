export type Dish = {
  id: string;
  restaurant_id: string;
  city: string;
  photo: string;
  is_open: boolean;
  jain: boolean;
  name: string;
  restaurant: string;
  price_inr: number;
  diet: "Veg" | "Egg" | "Non-veg";
  allergens: string[];
  spice?: number;
  prep_minutes: number;
  cuisine: string;
  restaurant_rating: number;
  eta_minutes: number;
};
export type Catalogue = {
  source: "synthetic" | "twiggy_v1";
  cities: string[];
  city: string;
  dishes: Dish[];
};
export function filterMenu(
  menu: Dish[],
  query: string,
  veg: boolean,
  budget: boolean,
) {
  // Every word must appear, in any order, in the dish, restaurant or cuisine.
  const words = query.toLowerCase().split(/\s+/).filter(Boolean);
  return menu.filter(
    (item) =>
      (!veg || item.diet === "Veg") &&
      (!budget || item.price_inr < 300) &&
      words.every((word) =>
        `${item.name} ${item.restaurant} ${item.cuisine}`
          .toLowerCase()
          .includes(word),
      ),
  );
}
