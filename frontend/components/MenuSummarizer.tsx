"use client";

import { useEffect, useRef, useState } from "react";
import { MenuForm } from "@/components/MenuForm";
import { MenuResults } from "@/components/MenuResults";
import { MenuApiError, summarizeMenu } from "@/lib/api";
import type { RestaurantMenu, SummarizeRequest } from "@/types/menu";

type State =
  | { status: "idle" | "loading" }
  | { status: "success"; menu: RestaurantMenu }
  | { status: "error"; message: string; timeout: boolean };

export function MenuSummarizer({ initialDate }: { initialDate: string }) {
  const [state, setState] = useState<State>({ status: "idle" });
  const active = useRef<AbortController | null>(null);
  const output = useRef<HTMLDivElement>(null);

  useEffect(() => () => active.current?.abort(), []);
  useEffect(() => {
    if (state.status === "success" || state.status === "error")
      output.current?.focus();
  }, [state]);

  async function submit(request: SummarizeRequest) {
    if (active.current) return;
    const controller = new AbortController();
    active.current = controller;
    setState({ status: "loading" });
    try {
      const menu = await summarizeMenu(request, controller.signal);
      if (!controller.signal.aborted) setState({ status: "success", menu });
    } catch (error) {
      if (!controller.signal.aborted)
        setState({
          status: "error",
          message:
            error instanceof Error
              ? error.message
              : "Unable to extract the menu.",
          timeout:
            error instanceof MenuApiError &&
            error.code.toLowerCase().includes("timeout"),
        });
    } finally {
      active.current = null;
    }
  }

  return (
    <div className="space-y-10">
      <div className="mx-auto max-w-3xl">
        <MenuForm
          initialDate={initialDate}
          loading={state.status === "loading"}
          onSubmit={submit}
        />
      </div>
      <div
        ref={output}
        tabIndex={-1}
        className="rounded-xl outline-none focus-visible:ring-2 focus-visible:ring-ring"
      >
        {state.status === "idle" && (
          <p className="text-center text-sm text-muted-foreground">
            Your extracted menu will appear here.
          </p>
        )}
        {state.status === "loading" && (
          <div
            role="status"
            className="mx-auto max-w-3xl rounded-xl border border-primary/20 bg-primary/5 p-6 text-center"
          >
            <p className="font-medium text-primary">
              Reading the page and extracting the menu…
            </p>
            <p className="mt-2 text-sm text-muted-foreground">
              This can take up to 90 seconds. Please keep this page open.
            </p>
          </div>
        )}
        {state.status === "error" && (
          <div
            role="alert"
            className="mx-auto max-w-3xl rounded-xl border border-red-200 bg-red-50/60 p-6"
          >
            <h2 className="font-semibold text-destructive">
              {state.timeout
                ? "Request timed out"
                : "Couldn’t extract the menu"}
            </h2>
            <p className="mt-2 text-sm leading-6">{state.message}</p>
            <p className="mt-3 text-xs text-muted-foreground">
              Your inputs are still above. Review them and try again.
            </p>
          </div>
        )}
        {state.status === "success" && (
          <div aria-live="polite">
            <MenuResults menu={state.menu} />
          </div>
        )}
      </div>
    </div>
  );
}
