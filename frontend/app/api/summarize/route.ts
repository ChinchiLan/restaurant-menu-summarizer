import { forwardToBackend } from "@/lib/server-proxy";
import { summarizeRequestSchema, restaurantMenuSchema } from "@/lib/validation";

export const runtime = "nodejs";
export const maxDuration = 110;

export async function POST(request: Request) {
  return forwardToBackend(
    request,
    "/api/summarize",
    summarizeRequestSchema,
    restaurantMenuSchema,
  );
}
