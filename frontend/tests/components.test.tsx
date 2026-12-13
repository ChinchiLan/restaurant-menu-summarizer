// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { afterEach, describe, expect, it, vi } from "vitest";
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MenuForm } from "@/components/MenuForm";
import { MenuResults } from "@/components/MenuResults";
import { MenuSummarizer } from "@/components/MenuSummarizer";
import { menu } from "./fixtures";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("form", () => {
  it("validates required input and a positive budget before submitting", async () => {
    const user = userEvent.setup();
    const submit = vi.fn();
    render(
      <MenuForm initialDate="2026-12-13" loading={false} onSubmit={submit} />,
    );
    await user.click(screen.getByRole("button", { name: "Summarize menu" }));
    expect(screen.getByRole("alert")).toHaveTextContent(
      "Enter a restaurant menu URL",
    );
    expect(submit).not.toHaveBeenCalled();
    await user.type(
      screen.getByLabelText(/Restaurant menu URL/),
      "https://restaurant.cz/menu",
    );
    await user.type(screen.getByLabelText(/Maximum price/), "0");
    await user.click(screen.getByRole("button", { name: "Summarize menu" }));
    expect(screen.getByRole("alert")).toHaveTextContent("greater than zero");
    expect(submit).not.toHaveBeenCalled();
  });
  it("submits optional preferences using numeric allergen IDs", async () => {
    const user = userEvent.setup();
    const submit = vi.fn();
    render(
      <MenuForm initialDate="2026-12-13" loading={false} onSubmit={submit} />,
    );
    await user.type(
      screen.getByLabelText(/Restaurant menu URL/),
      "https://restaurant.cz/menu",
    );
    await user.type(screen.getByLabelText(/Maximum price/), "200");
    await user.click(screen.getByRole("button", { name: /Exclude allergens/ }));
    await user.click(
      await screen.findByRole("checkbox", { name: /7\.\s*Milk/ }),
    );
    await user.keyboard("{Escape}");
    await user.click(screen.getByRole("button", { name: "Summarize menu" }));
    expect(submit).toHaveBeenCalledWith({
      url: "https://restaurant.cz/menu",
      date: "2026-12-13",
      preferences: { price: 200, allergens: [7] },
    });
  });
});

describe("results", () => {
  it("shows meals and unknown values without inventing information", () => {
    render(<MenuResults menu={menu} />);
    expect(
      screen.getByRole("heading", { name: "Test restaurant" }),
    ).toBeVisible();
    expect(screen.getByText("Zeleninová polévka")).toBeVisible();
    expect(screen.getAllByText("Unavailable").length).toBeGreaterThan(0);
    expect(screen.getByText(/Always verify allergens/)).toBeVisible();
  });
  it("distinguishes no daily menu from no matching meals", () => {
    const { rerender } = render(
      <MenuResults menu={{ ...menu, daily_menu: false, menu_items: [] }} />,
    );
    expect(
      screen.getByRole("heading", { name: "No daily menu detected" }),
    ).toBeVisible();
    rerender(<MenuResults menu={{ ...menu, menu_items: [] }} />);
    expect(
      screen.getByRole("heading", { name: "No meals match your filters" }),
    ).toBeVisible();
  });
});

it("shows initial/loading/success states and prevents duplicate submissions", async () => {
  const user = userEvent.setup();
  let resolve!: (response: Response) => void;
  const fetchMock = vi.fn(
    () =>
      new Promise<Response>((done) => {
        resolve = done;
      }),
  );
  vi.stubGlobal("fetch", fetchMock);
  render(<MenuSummarizer initialDate="2026-12-13" />);
  expect(
    screen.queryByRole("region", { name: "Menu results" }),
  ).not.toBeInTheDocument();
  await user.type(
    screen.getByLabelText(/Restaurant menu URL/),
    "https://restaurant.cz/menu",
  );
  await user.click(screen.getByRole("button", { name: "Summarize menu" }));
  expect(screen.getByRole("status")).toHaveTextContent("Reading the page");
  const button = screen.getByRole("button", { name: "Extracting menu…" });
  expect(button).toBeDisabled();
  await user.click(button);
  expect(fetchMock).toHaveBeenCalledTimes(1);
  resolve(Response.json(menu));
  await waitFor(() =>
    expect(
      screen.getByRole("heading", { name: "Test restaurant" }),
    ).toBeVisible(),
  );
  const [url, options] = fetchMock.mock.calls[0] as unknown as [
    string,
    RequestInit,
  ];
  expect(url).toBe("/api/summarize");
  expect(options.headers).toEqual({ "Content-Type": "application/json" });
  expect(JSON.parse(options.body as string)).not.toHaveProperty("preferences");
});

it.each([
  [
    503,
    "frontend/backendUnavailable",
    "Backend unavailable",
    "Couldn’t extract the menu",
  ],
  [
    502,
    "restaurantMenuSummarizer/llm/extractionFailed",
    "LLM extraction failed",
    "Couldn’t extract the menu",
  ],
  [504, "frontend/timeout", "Extraction timed out", "Request timed out"],
])(
  "displays %s errors and preserves input for retry",
  async (status, code, message, title) => {
    const user = userEvent.setup();
    vi.stubGlobal(
      "fetch",
      vi
        .fn()
        .mockResolvedValue(
          Response.json({ error: { code, message } }, { status }),
        ),
    );
    render(<MenuSummarizer initialDate="2026-12-13" />);
    await user.type(
      screen.getByLabelText(/Restaurant menu URL/),
      "https://restaurant.cz/menu",
    );
    await user.click(screen.getByRole("button", { name: "Summarize menu" }));
    expect(await screen.findByRole("heading", { name: title })).toBeVisible();
    expect(screen.getByRole("alert")).toHaveTextContent(message);
    expect(screen.getByLabelText(/Restaurant menu URL/)).toHaveValue(
      "https://restaurant.cz/menu",
    );
    expect(
      screen.getByRole("button", { name: "Summarize menu" }),
    ).toBeEnabled();
  },
);
