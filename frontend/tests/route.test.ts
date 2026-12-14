import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { POST } from "@/app/api/summarize/route";
import { menu } from "./fixtures";

const payload = { url: "https://restaurant.cz/menu", date: "2026-12-13" };
const fetchMock = vi.fn();
function request(
  body: unknown = payload,
  headers: Record<string, string> = {},
) {
  return new Request("http://localhost:3001/api/summarize", {
    method: "POST",
    headers: { "Content-Type": "application/json", ...headers },
    body: JSON.stringify(body),
  });
}
beforeEach(() => {
  vi.stubGlobal("fetch", fetchMock);
  fetchMock.mockReset();
  vi.stubEnv("BACKEND_URL", "http://127.0.0.1:3000");
  vi.stubEnv("BACKEND_API_KEY", "test-private-key");
});
afterEach(() => {
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
});

describe("server-side proxy", () => {
  it("forwards validated input, attaches the private key only upstream, and disables caching/redirects", async () => {
    fetchMock.mockResolvedValue(Response.json(menu));
    const response = await POST(request());
    expect(response.status).toBe(200);
    expect(await response.json()).toEqual(menu);
    expect(response.headers.get("cache-control")).toBe("no-store");
    const [url, options] = fetchMock.mock.calls[0];
    expect(String(url)).toBe("http://127.0.0.1:3000/api/summarize");
    expect(options.headers["x-api-key"]).toBe("test-private-key");
    expect(options.redirect).toBe("error");
    expect(JSON.parse(options.body)).toEqual(payload);
    expect(JSON.stringify(await (await POST(request())).json())).not.toContain(
      "test-private-key",
    );
  });
  it("rejects invalid input without calling the backend", async () => {
    expect(
      (await POST(request({ ...payload, date: "2026-02-30" }))).status,
    ).toBe(400);
    expect(fetchMock).not.toHaveBeenCalled();
  });
  it("rejects malformed JSON", async () => {
    const response = await POST(
      new Request("http://localhost:3001/api/summarize", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: "{",
      }),
    );
    expect(response.status).toBe(400);
    expect(fetchMock).not.toHaveBeenCalled();
  });
  it("rejects oversized request bodies before forwarding", async () => {
    expect(
      (await POST(request({ ...payload, extra: "x".repeat(9000) }))).status,
    ).toBe(413);
    expect(fetchMock).not.toHaveBeenCalled();
  });
  it("rejects cross-origin calls", async () => {
    expect(
      (await POST(request(payload, { Origin: "https://other.example" })))
        .status,
    ).toBe(403);
    expect(fetchMock).not.toHaveBeenCalled();
  });
  it.each([3001, 3002])(
    "accepts the browser Host through standalone or tunnel port %s",
    async (port) => {
      fetchMock.mockResolvedValue(Response.json(menu));
      const response = await POST(
        new Request("http://0.0.0.0:3001/api/summarize", {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            Host: `127.0.0.1:${port}`,
            Origin: `http://127.0.0.1:${port}`,
          },
          body: JSON.stringify(payload),
        }),
      );
      expect(response.status).toBe(200);
    },
  );
  it("does not trust a spoofed forwarded host", async () => {
    const response = await POST(
      request(payload, {
        Host: "localhost:3001",
        Origin: "https://attacker.example",
        "x-forwarded-host": "attacker.example",
      }),
    );
    expect(response.status).toBe(403);
    expect(fetchMock).not.toHaveBeenCalled();
  });
  it("rejects non-JSON calls", async () => {
    expect(
      (await POST(request(payload, { "Content-Type": "text/plain" }))).status,
    ).toBe(415);
  });
  it("reports missing server configuration without exposing credentials", async () => {
    vi.stubEnv("BACKEND_API_KEY", "");
    expect((await POST(request())).status).toBe(500);
    expect(fetchMock).not.toHaveBeenCalled();
  });
  it("passes through a safe backend extraction error without details", async () => {
    fetchMock.mockResolvedValue(
      Response.json(
        {
          error: {
            code: "restaurantMenuSummarizer/llm/extractionFailed",
            message: "LLM extraction failed",
            details: { secret: "not-for-the-browser" },
          },
        },
        { status: 502 },
      ),
    );
    const response = await POST(request());
    expect(response.status).toBe(502);
    expect(await response.json()).toEqual({
      error: {
        code: "restaurantMenuSummarizer/llm/extractionFailed",
        message: "LLM extraction failed",
      },
    });
  });
  it("sanitizes backend authentication errors", async () => {
    fetchMock.mockResolvedValue(
      Response.json(
        { error: { message: "test-private-key" } },
        { status: 401 },
      ),
    );
    const response = await POST(request());
    expect(response.status).toBe(502);
    expect(await response.text()).not.toContain("test-private-key");
  });
  it("sanitizes malformed upstream errors", async () => {
    fetchMock.mockResolvedValue(
      new Response("<h1>Internal traceback</h1>", { status: 500 }),
    );
    expect(await (await POST(request())).text()).not.toContain("traceback");
  });
  it("validates successful backend output", async () => {
    fetchMock.mockResolvedValue(
      Response.json({ ...menu, menu_items: [{ name: "invalid" }] }),
    );
    expect((await POST(request())).status).toBe(502);
  });
  it("distinguishes an unavailable backend", async () => {
    fetchMock.mockRejectedValue(new TypeError("connect ECONNREFUSED"));
    const response = await POST(request());
    expect(response.status).toBe(503);
    expect((await response.json()).error.code).toBe(
      "frontend/backendUnavailable",
    );
  });
  it("distinguishes a timeout", async () => {
    fetchMock.mockRejectedValue(new DOMException("deadline", "TimeoutError"));
    const response = await POST(request());
    expect(response.status).toBe(504);
    expect((await response.json()).error.code).toBe("frontend/timeout");
  });
  it("keeps the backend's own timeout status", async () => {
    fetchMock.mockResolvedValue(
      Response.json(
        {
          error: {
            code: "restaurantMenuSummarizer/request/timeout",
            message: "Request timeout",
          },
        },
        { status: 504 },
      ),
    );
    expect((await POST(request())).status).toBe(504);
  });
});
