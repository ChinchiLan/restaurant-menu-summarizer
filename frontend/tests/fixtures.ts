import type { RestaurantMenu } from "@/types/menu";

export const menu: RestaurantMenu = {
  restaurant_name: "Test restaurant",
  date: "2026-12-13",
  day_of_week: "Neděle",
  daily_menu: true,
  recommendedMeal: null,
  menu_items: [
    {
      name: "Zeleninová polévka",
      category: "polévka",
      price: 55,
      allergens: ["9"],
      weight: "250 ml",
    },
    {
      name: "Unknown details",
      category: "ostatní",
      price: null,
      allergens: null,
      weight: null,
    },
  ],
};
