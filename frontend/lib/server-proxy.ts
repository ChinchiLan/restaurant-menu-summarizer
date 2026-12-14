import { NextResponse } from "next/server";
import type { z } from "zod";

const TIMEOUT_MS = 100_000; // Longer than FastAPI's default 90-second extraction deadline.
const BODY_LIMIT = 8192;

function failure(status: number, code: string, message: string) {
  return NextResponse.json(
    { error: { code, message } },
    { status, headers: { "Cache-Control": "no-store" } },
  );
}

export async function forwardToBackend(
  request: Request,
  path: "/api/summarize" | "/api/ask",
  requestSchema: z.ZodType,
  responseSchema: z.ZodType,
) {
  const origin = request.headers.get("origin");
  // Standalone Next.js uses its bind address in request.url. The browser's
  // Host includes the public port (including an SSH tunnel); ignore forwarded headers.
  const requestUrl = new URL(request.url);
  const host = request.headers.get("host") ?? requestUrl.host;
  if (origin && origin !== `${requestUrl.protocol}//${host}`) {
    return failure(
      403,
      "frontend/origin",
      "Cross-origin requests are not allowed.",
    );
  }
  if (
    !request.headers
      .get("content-type")
      ?.toLowerCase()
      .startsWith("application/json")
  ) {
    return failure(415, "frontend/contentType", "Send a JSON request body.");
  }

  let raw: unknown;
  try {
    const reader = request.body?.getReader();
    if (!reader)
      return failure(
        400,
        "frontend/invalidInput",
        "A request body is required.",
      );
    const chunks: Uint8Array[] = [];
    let length = 0;
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      length += value.byteLength;
      if (length > BODY_LIMIT) {
        await reader.cancel();
        return failure(
          413,
          "frontend/bodyTooLarge",
          "The request body is too large.",
        );
      }
      chunks.push(value);
    }
    raw = JSON.parse(Buffer.concat(chunks).toString("utf8"));
  } catch {
    return failure(400, "frontend/invalidInput", "Send valid JSON.");
  }
  const input = requestSchema.safeParse(raw);
  if (!input.success)
    return failure(400, "frontend/invalidInput", input.error.issues[0].message);

  const key = process.env.BACKEND_API_KEY;
  let endpoint: URL;
  try {
    if (!key || !process.env.BACKEND_URL)
      throw new Error("Missing configuration");
    const base = new URL(process.env.BACKEND_URL);
    if (
      !["http:", "https:"].includes(base.protocol) ||
      base.username ||
      base.password
    )
      throw new Error("Invalid configuration");
    endpoint = new URL(path, base);
  } catch {
    return failure(
      500,
      "frontend/configuration",
      "The app's backend connection is not configured. Check the server environment.",
    );
  }

  try {
    const response = await fetch(endpoint, {
      method: "POST",
      headers: { "Content-Type": "application/json", "x-api-key": key! },
      body: JSON.stringify(input.data),
      signal: AbortSignal.any([
        request.signal,
        AbortSignal.timeout(TIMEOUT_MS),
      ]),
      cache: "no-store",
      redirect: "error", // Never forward the credential through an upstream redirect.
    });
    if ([401, 403].includes(response.status)) {
      return failure(
        502,
        "frontend/backendAuthentication",
        "The app could not authenticate with the backend. Check the server API-key configuration.",
      );
    }
    const body = await response.json().catch(() => null);
    if (!response.ok) {
      const upstream = body?.error;
      const safe =
        typeof upstream?.code === "string" &&
        typeof upstream?.message === "string" &&
        upstream.code.startsWith("restaurantMenuSummarizer/") &&
        !upstream.message.includes(key!);
      return failure(
        response.status === 504 ? 504 : response.status === 400 ? 400 : 502,
        safe ? upstream.code : "frontend/backendError",
        safe
          ? upstream.message.slice(0, 1000)
          : "The backend could not process this request. Please try again.",
      );
    }
    const menu = responseSchema.safeParse(body);
    if (!menu.success)
      return failure(
        502,
        "frontend/invalidResponse",
        "The backend returned an unexpected response format.",
      );
    return NextResponse.json(menu.data, {
      headers: { "Cache-Control": "no-store" },
    });
  } catch (error) {
    if (
      error instanceof Error &&
      ["TimeoutError", "AbortError"].includes(error.name)
    ) {
      return failure(
        504,
        "frontend/timeout",
        "The request timed out. Please try again.",
      );
    }
    return failure(
      503,
      "frontend/backendUnavailable",
      "The Python backend is unavailable. Make sure it is running and try again.",
    );
  }
}
