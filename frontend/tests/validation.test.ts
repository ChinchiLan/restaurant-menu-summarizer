import { describe, expect, it } from "vitest";
import { calendarDate, summarizeRequestSchema } from "@/lib/validation";
import { pragueToday } from "@/lib/dates";

const valid = { url: "https://restaurant.cz/menu", date: "2026-12-13" };

describe("request validation", () => {
  it("allows optional preferences and trims URLs", () => {
    expect(
      summarizeRequestSchema.parse({ ...valid, url: ` ${valid.url} ` }),
    ).toEqual(valid);
    expect(
      summarizeRequestSchema.safeParse({
        ...valid,
        preferences: { price: 200.5, allergens: [1, 14] },
      }).success,
    ).toBe(true);
  });
  it.each([
    "",
    "restaurant.cz",
    "file:///etc/passwd",
    "ftp://restaurant.cz",
    "https://user:pass@restaurant.cz",
  ])("rejects unsafe or invalid URL %s", (url) => {
    expect(summarizeRequestSchema.safeParse({ ...valid, url }).success).toBe(
      false,
    );
  });
  it.each(["", "2026-02-29", "2026-04-31", "2026-13-01", "13.12.2026"])(
    "rejects invalid date %s",
    (date) => {
      expect(calendarDate.safeParse(date).success).toBe(false);
    },
  );
  it("accepts a leap day", () =>
    expect(calendarDate.safeParse("2028-02-29").success).toBe(true));
  it.each([0, -1, Infinity, NaN, "200"])(
    "rejects invalid budget %s",
    (price) => {
      expect(
        summarizeRequestSchema.safeParse({ ...valid, preferences: { price } })
          .success,
      ).toBe(false);
    },
  );
  it.each([[0], [15], [1.5], ["7"]])(
    "rejects invalid allergen numbers %s",
    (allergens) => {
      expect(
        summarizeRequestSchema.safeParse({
          ...valid,
          preferences: { allergens },
        }).success,
      ).toBe(false);
    },
  );
});

it.each([
  ["2026-12-12T23:30:00Z", "2026-12-13"],
  ["2026-07-12T22:30:00Z", "2026-07-13"],
])(
  "defaults to Prague date across winter/summer midnight (%s)",
  (now, expected) => {
    expect(pragueToday(new Date(now))).toBe(expected);
  },
);
