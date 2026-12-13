export type MenuCategory =
  | "polévka"
  | "hlavní jídlo"
  | "příloha"
  | "dezert"
  | "nápoj"
  | "ostatní";

export interface MenuItem {
  name: string;
  category: MenuCategory;
  price: number | null;
  allergens: string[] | null;
  weight: string | null;
}

export interface RestaurantMenu {
  restaurant_name: string;
  date: string;
  day_of_week: string;
  menu_items: MenuItem[];
  daily_menu: boolean;
  recommendedMeal: string | null;
}

export interface SummarizeRequest {
  url: string;
  date: string;
  preferences?: { price?: number; allergens?: number[] };
}

export interface ApiErrorBody {
  error: { code: string; message: string };
}
