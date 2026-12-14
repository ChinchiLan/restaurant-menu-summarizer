import type { RestaurantMenu, SummarizeRequest } from "@/types/menu";
import { restaurantMenuSchema } from "@/lib/validation";
import {
  askResponseSchema,
  type AskRequest,
  type AskResponse,
} from "@/lib/rag";
import type { z } from "zod";

export class MenuApiError extends Error {
  constructor(
    message: string,
    public readonly code: string,
  ) {
    super(message);
    this.name = "MenuApiError";
  }
}

export async function summarizeMenu(
  payload: SummarizeRequest,
  signal?: AbortSignal,
): Promise<RestaurantMenu> {
  return requestData("/api/summarize", payload, restaurantMenuSchema, signal);
}

export async function askMenus(
  payload: AskRequest,
  signal?: AbortSignal,
): Promise<AskResponse> {
  return requestData("/api/ask", payload, askResponseSchema, signal);
}

async function requestData<T>(
  path: string,
  payload: unknown,
  schema: z.ZodType<T>,
  signal?: AbortSignal,
): Promise<T> {
  try {
    const response = await fetch(path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
      signal: signal
        ? AbortSignal.any([signal, AbortSignal.timeout(115_000)])
        : AbortSignal.timeout(115_000),
    });
    const body = await response.json().catch(() => null);
    if (!response.ok) {
      throw new MenuApiError(
        typeof body?.error?.message === "string"
          ? body.error.message
          : "Unable to process the request. Please try again.",
        typeof body?.error?.code === "string"
          ? body.error.code
          : "frontend/requestFailed",
      );
    }
    const result = schema.safeParse(body);
    if (!result.success)
      throw new MenuApiError(
        "The server returned an unexpected response format.",
        "frontend/invalidResponse",
      );
    return result.data;
  } catch (error) {
    if (error instanceof MenuApiError) throw error;
    if (
      error instanceof Error &&
      ["TimeoutError", "AbortError"].includes(error.name)
    ) {
      throw new MenuApiError(
        "The request timed out. Please try again.",
        "frontend/timeout",
      );
    }
    throw new MenuApiError(
      "Unable to reach the app. Check your connection and try again.",
      "frontend/unavailable",
    );
  }
}
