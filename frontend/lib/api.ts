import type { RestaurantMenu, SummarizeRequest } from "@/types/menu";
import { restaurantMenuSchema } from "@/lib/validation";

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
  try {
    const response = await fetch("/api/summarize", {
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
    const result = restaurantMenuSchema.safeParse(body);
    if (!result.success)
      throw new MenuApiError(
        "The server returned an unexpected menu format.",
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
        "The request timed out. Extraction can take up to 90 seconds; please try again.",
        "frontend/timeout",
      );
    }
    throw new MenuApiError(
      "Unable to reach the app. Check your connection and try again.",
      "frontend/unavailable",
    );
  }
}
