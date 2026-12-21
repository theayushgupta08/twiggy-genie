export type Dish = {
  id: string;
  name: string;
  restaurant: string;
  price_inr: number;
  diet: "Veg" | "Egg" | "Non-veg";
  allergens: string[];
  prep_minutes: number;
};
export type Catalogue = { source: "synthetic"; cities: Record<string, Dish[]> };
export function filterMenu(
  menu: Dish[],
  query: string,
  veg: boolean,
  budget: boolean,
) {
  return menu.filter(
    (item) =>
      (!veg || item.diet === "Veg") &&
      (!budget || item.price_inr < 300) &&
      [item.name, item.restaurant].some((value) =>
        value.toLowerCase().includes(query.trim().toLowerCase()),
      ),
  );
}
