// @vitest-environment jsdom
import "@testing-library/jest-dom/vitest";
import { afterEach, expect, it, vi } from "vitest";
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MenuQuestions } from "@/components/MenuQuestions";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});
async function openForm() {
  const user = userEvent.setup();
  render(<MenuQuestions initialDate="2026-12-10" />);
  await user.click(screen.getByText("Ask about saved menus"));
  return user;
}

it("validates before sending and uses the selected date", async () => {
  const fetchMock = vi
    .fn()
    .mockResolvedValue(
      Response.json({
        status: "no_menus",
        answer: "No saved menus.",
        sources: [],
      }),
    );
  vi.stubGlobal("fetch", fetchMock);
  const user = await openForm();
  await user.click(screen.getByRole("button", { name: "Ask menus" }));
  expect(screen.getByRole("alert")).toHaveTextContent("Enter a question");
  expect(fetchMock).not.toHaveBeenCalled();
  await user.type(screen.getByLabelText("Your question"), "What soups?");
  await user.click(screen.getByRole("button", { name: "Ask menus" }));
  expect(await screen.findByText("No saved menus.")).toBeVisible();
  expect(JSON.parse(fetchMock.mock.calls[0][1].body)).toEqual({
    question: "What soups?",
    date: "2026-12-10",
  });
});

it("disables repeated submissions while waiting", async () => {
  let release!: (response: Response) => void;
  const fetchMock = vi.fn(
    () =>
      new Promise<Response>((resolve) => {
        release = resolve;
      }),
  );
  vi.stubGlobal("fetch", fetchMock);
  const user = await openForm();
  await user.type(screen.getByLabelText("Your question"), "What soups?");
  await user.click(screen.getByRole("button", { name: "Ask menus" }));
  expect(screen.getByRole("button", { name: "Searching…" })).toBeDisabled();
  expect(screen.getByLabelText("Your question")).toBeDisabled();
  release(
    Response.json({
      status: "insufficient_context",
      answer: "Not enough information.",
      sources: [],
    }),
  );
  expect(await screen.findByText("Not enough information.")).toBeVisible();
  expect(fetchMock).toHaveBeenCalledTimes(1);
});

it("renders source links as data and answers as plain text", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn().mockResolvedValue(
      Response.json({
        status: "answered",
        answer: "Soup costs 45 CZK [S1]. <script>bad()</script>",
        sources: [
          {
            id: "S1",
            restaurant_name: "Test restaurant",
            meal_name: "Soup",
            date: "2026-12-10",
            url: "https://example.com/menu",
          },
        ],
      }),
    ),
  );
  const user = await openForm();
  await user.type(screen.getByLabelText("Your question"), "What soups?");
  await user.click(screen.getByRole("button", { name: "Ask menus" }));
  const link = await screen.findByRole("link", { name: /Test restaurant/ });
  expect(link).toHaveAttribute("href", "https://example.com/menu");
  expect(screen.getByText(/<script>bad/)).toBeVisible();
  expect(document.querySelector("script")).toBeNull();
});

it("shows a backend error without replacing the question", async () => {
  vi.stubGlobal(
    "fetch",
    vi
      .fn()
      .mockResolvedValue(
        Response.json(
          {
            error: {
              message: "Service unavailable",
              code: "rag/providerFailed",
            },
          },
          { status: 502 },
        ),
      ),
  );
  const user = await openForm();
  await user.type(screen.getByLabelText("Your question"), "What soups?");
  await user.click(screen.getByRole("button", { name: "Ask menus" }));
  expect(await screen.findByRole("alert")).toHaveTextContent(
    "Service unavailable",
  );
  expect(screen.getByLabelText("Your question")).toHaveValue("What soups?");
});
