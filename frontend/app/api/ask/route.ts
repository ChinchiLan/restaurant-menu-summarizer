import { forwardToBackend } from "@/lib/server-proxy";
import { askRequestSchema, askResponseSchema } from "@/lib/rag";

export const runtime = "nodejs";
export const maxDuration = 110;

export async function POST(request: Request) {
  return forwardToBackend(
    request,
    "/api/ask",
    askRequestSchema,
    askResponseSchema,
  );
}
