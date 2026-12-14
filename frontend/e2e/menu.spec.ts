import { test, expect } from "@playwright/test";
import { menu } from "../tests/fixtures";

test("asks about saved menus and shows original sources", async ({ page }) => {
  await page.route("**/api/ask", async (route) => {
    expect(route.request().postDataJSON()).toEqual({
      question: "What soups are listed?",
      date: "2026-12-10",
    });
    expect(route.request().headers()["x-api-key"]).toBeUndefined();
    await route.fulfill({
      json: {
        status: "answered",
        answer: "Vegetable soup is listed for 55 CZK [S1].",
        sources: [
          {
            id: "S1",
            restaurant_name: "Test restaurant",
            meal_name: "Vegetable soup",
            date: "2026-12-10",
            url: "https://example.com/menu",
          },
        ],
      },
    });
  });
  await page.goto("/");
  await page.getByText("Ask about saved menus", { exact: true }).click();
  await page.getByLabel("Your question").fill("What soups are listed?");
  await page.getByLabel("Date to search").fill("2026-12-10");
  await page.getByRole("button", { name: "Ask menus", exact: true }).click();
  await expect(
    page.getByText("Vegetable soup is listed for 55 CZK [S1]."),
  ).toBeVisible();
  await expect(
    page.getByRole("link", { name: /Test restaurant/ }),
  ).toHaveAttribute("href", "https://example.com/menu");
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth,
    ),
  ).toBe(true);
});

test("form, loading, results and mobile layout", async ({ page }) => {
  let release!: () => void;
  const gate = new Promise<void>((resolve) => {
    release = resolve;
  });
  await page.route("**/api/summarize", async (route) => {
    const body = route.request().postDataJSON();
    expect(body.preferences).toEqual({ price: 200, allergens: [7] });
    expect(route.request().headers()["x-api-key"]).toBeUndefined();
    await gate;
    await route.fulfill({ json: menu });
  });
  await page.goto("/");
  await expect(
    page.getByRole("heading", { name: "Restaurant Menu Summarizer" }),
  ).toBeVisible();
  await page.getByRole("button", { name: "Summarize menu" }).click();
  await expect(
    page.getByRole("alert").filter({ hasText: "Enter a restaurant menu URL" }),
  ).toBeVisible();
  await page
    .getByLabel("Restaurant menu URL")
    .fill("https://restaurant.cz/menu");
  await page.getByLabel("Maximum price").fill("200");
  await page.getByRole("button", { name: /Exclude allergens/ }).click();
  await page.getByRole("checkbox", { name: "7. Milk" }).check();
  await page.keyboard.press("Escape");
  await page.getByRole("button", { name: "Summarize menu" }).click();
  await expect(page.getByRole("status")).toContainText("Reading the page");
  await expect(
    page.getByRole("button", { name: "Extracting menu…" }),
  ).toBeDisabled();
  release();
  await expect(
    page.getByRole("heading", { name: "Test restaurant" }),
  ).toBeVisible();
  await expect(
    page.getByRole("cell", { name: /Zeleninová polévka/ }),
  ).toBeVisible();
  expect(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= window.innerWidth,
    ),
  ).toBe(true);
  await page.screenshot({
    path: `test-results/menu-${test.info().project.name}.png`,
    fullPage: true,
  });
});

test("empty and failure states", async ({ page }) => {
  const scenarios = [
    {
      status: 200,
      body: { ...menu, daily_menu: false, menu_items: [] },
      heading: "No daily menu detected",
    },
    {
      status: 200,
      body: { ...menu, menu_items: [] },
      heading: "No meals match your filters",
    },
    {
      status: 503,
      body: {
        error: {
          code: "frontend/backendUnavailable",
          message: "The Python backend is unavailable.",
        },
      },
      heading: "Couldn’t extract the menu",
    },
    {
      status: 504,
      body: {
        error: {
          code: "frontend/timeout",
          message: "Menu extraction timed out.",
        },
      },
      heading: "Request timed out",
    },
  ];
  await page.goto("/");
  await page
    .getByLabel("Restaurant menu URL")
    .fill("https://restaurant.cz/menu");
  for (const scenario of scenarios) {
    await page.route("**/api/summarize", (route) =>
      route.fulfill({ status: scenario.status, json: scenario.body }),
    );
    await page.getByRole("button", { name: "Summarize menu" }).click();
    await expect(
      page.getByRole("heading", { name: scenario.heading }),
    ).toBeVisible();
    await page.unroute("**/api/summarize");
  }
});
