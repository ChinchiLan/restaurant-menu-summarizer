import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { POST } from "@/app/api/ask/route";

const fetchMock = vi.fn();
const payload = { question: "What soups are listed?", date: "2026-12-10" };
const empty = {
  status: "no_menus",
  answer: "Summarize menus first.",
  sources: [],
};
function request(body: unknown = payload) {
  return new Request("http://0.0.0.0:3001/api/ask", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Host: "127.0.0.1:3002",
      Origin: "http://127.0.0.1:3002",
    },
    body: JSON.stringify(body),
  });
}
beforeEach(() => {
  fetchMock.mockReset();
  vi.stubGlobal("fetch", fetchMock);
  vi.stubEnv("BACKEND_URL", "http://backend:3000");
  vi.stubEnv("BACKEND_API_KEY", "private-key");
});
afterEach(() => {
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
});

it("forwards questions with authentication and no browser credential", async () => {
  fetchMock.mockResolvedValue(Response.json(empty));
  const result = await POST(request());
  expect(result.status).toBe(200);
  expect(await result.json()).toEqual(empty);
  const [url, options] = fetchMock.mock.calls[0];
  expect(String(url)).toBe("http://backend:3000/api/ask");
  expect(options.headers["x-api-key"]).toBe("private-key");
  expect(JSON.parse(options.body)).toEqual(payload);
});
it("rejects invalid questions before making a request", async () => {
  expect((await POST(request({ ...payload, question: " " }))).status).toBe(400);
  expect(fetchMock).not.toHaveBeenCalled();
});
it("rejects non-http source links from an upstream response", async () => {
  fetchMock.mockResolvedValue(
    Response.json({
      status: "answered",
      answer: "Soup [S1].",
      sources: [
        {
          id: "S1",
          restaurant_name: "Test",
          meal_name: "Soup",
          date: payload.date,
          url: "javascript:alert(1)",
        },
      ],
    }),
  );
  expect((await POST(request())).status).toBe(502);
});
it("sanitizes backend authentication errors", async () => {
  fetchMock.mockResolvedValue(
    Response.json({ error: { message: "private-key" } }, { status: 401 }),
  );
  const response = await POST(request());
  expect(response.status).toBe(502);
  expect(await response.text()).not.toContain("private-key");
});
