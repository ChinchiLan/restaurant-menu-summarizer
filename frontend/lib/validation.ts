import { z } from "zod";

export const calendarDate = z
  .string()
  .regex(/^\d{4}-\d{2}-\d{2}$/, "Choose a valid date.")
  .refine((value) => {
    const date = new Date(`${value}T12:00:00Z`);
    return (
      !Number.isNaN(date.getTime()) && date.toISOString().slice(0, 10) === value
    );
  }, "Choose a valid calendar date.");

export const summarizeRequestSchema = z.object({
  url: z
    .string()
    .trim()
    .min(1, "Enter a restaurant menu URL.")
    .max(2048, "The URL is too long.")
    .refine((value) => {
      try {
        const url = new URL(value);
        return (
          ["http:", "https:"].includes(url.protocol) &&
          !url.username &&
          !url.password
        );
      } catch {
        return false;
      }
    }, "Enter a full http:// or https:// URL without credentials."),
  date: calendarDate,
  preferences: z
    .object({
      price: z
        .number()
        .finite()
        .positive("Maximum price must be greater than zero.")
        .optional(),
      allergens: z.array(z.number().int().min(1).max(14)).max(14).optional(),
    })
    .optional(),
});

export const restaurantMenuSchema = z.object({
  restaurant_name: z.string(),
  date: calendarDate,
  day_of_week: z.string(),
  menu_items: z.array(
    z.object({
      name: z.string().min(1),
      category: z.enum([
        "polévka",
        "hlavní jídlo",
        "příloha",
        "dezert",
        "nápoj",
        "ostatní",
      ]),
      price: z.number().finite().nonnegative().nullable(),
      allergens: z.array(z.string().regex(/^(?:[1-9]|1[0-4])$/)).nullable(),
      weight: z.string().nullable(),
    }),
  ),
  daily_menu: z.boolean(),
  recommendedMeal: z.string().nullable(),
});
