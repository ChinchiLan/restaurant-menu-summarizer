import { z } from "zod";
import { calendarDate } from "@/lib/validation";

export const askRequestSchema = z
  .object({
    question: z
      .string()
      .trim()
      .min(3, "Enter a question of at least 3 characters.")
      .max(500),
    date: calendarDate,
  })
  .strict();

export const askResponseSchema = z.object({
  status: z.enum(["answered", "no_menus", "insufficient_context"]),
  answer: z.string().min(1).max(3000),
  sources: z
    .array(
      z.object({
        id: z.string().regex(/^S\d+$/),
        restaurant_name: z.string(),
        meal_name: z.string(),
        date: calendarDate,
        url: z
          .string()
          .url()
          .refine((value) => {
            const url = new URL(value);
            return (
              ["http:", "https:"].includes(url.protocol) &&
              !url.username &&
              !url.password
            );
          }),
      }),
    )
    .max(5),
});

export type AskRequest = z.infer<typeof askRequestSchema>;
export type AskResponse = z.infer<typeof askResponseSchema>;
