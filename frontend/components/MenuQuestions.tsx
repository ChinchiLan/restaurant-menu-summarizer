"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { askMenus } from "@/lib/api";
import { askRequestSchema, type AskResponse } from "@/lib/rag";
import { displayDate } from "@/lib/dates";

type State =
  | { status: "idle" | "loading" }
  | { status: "success"; result: AskResponse }
  | { status: "error"; message: string };

export function MenuQuestions({ initialDate }: { initialDate: string }) {
  const [question, setQuestion] = useState("");
  const [date, setDate] = useState(initialDate);
  const [state, setState] = useState<State>({ status: "idle" });
  const active = useRef<AbortController | null>(null);
  useEffect(() => () => active.current?.abort(), []);

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (active.current) return;
    const input = askRequestSchema.safeParse({ question, date });
    if (!input.success) {
      setState({ status: "error", message: input.error.issues[0].message });
      return;
    }
    const controller = new AbortController();
    active.current = controller;
    setState({ status: "loading" });
    try {
      const result = await askMenus(input.data, controller.signal);
      if (!controller.signal.aborted) setState({ status: "success", result });
    } catch (error) {
      if (!controller.signal.aborted)
        setState({
          status: "error",
          message:
            error instanceof Error
              ? error.message
              : "Unable to answer this question.",
        });
    } finally {
      active.current = null;
    }
  }

  return (
    <details className="rounded-2xl border border-border bg-white px-5 py-4 sm:px-6">
      <summary className="cursor-pointer text-sm font-medium">
        Ask about saved menus
      </summary>
      <div className="mt-5 space-y-4">
        <p
          id="question-help"
          className="text-sm leading-6 text-muted-foreground"
        >
          Summarize menus above first, then ask a question such as “What soups
          are listed?” Searches saved menus for one date, until the cache
          expires at Prague midnight.
        </p>
        <form
          onSubmit={submit}
          noValidate
          className="space-y-3"
          aria-label="Menu questions"
        >
          <fieldset disabled={state.status === "loading"} className="space-y-3">
            <Label htmlFor="menu-question">Your question</Label>
            <Input
              id="menu-question"
              value={question}
              onChange={(event) => {
                setQuestion(event.target.value);
                setState({ status: "idle" });
              }}
              maxLength={500}
              required
              aria-describedby="question-help"
              placeholder="Ask about the menus…"
            />
            <div className="flex flex-wrap items-end gap-3">
              <div className="space-y-1.5">
                <Label htmlFor="question-date">Date to search</Label>
                <Input
                  id="question-date"
                  type="date"
                  value={date}
                  required
                  onChange={(event) => {
                    setDate(event.target.value);
                    setState({ status: "idle" });
                  }}
                />
              </div>
              <Button type="submit">
                {state.status === "loading" ? "Searching…" : "Ask menus"}
              </Button>
            </div>
          </fieldset>
        </form>
        {state.status === "loading" && (
          <p role="status" className="text-sm text-muted-foreground">
            Searching saved dishes and preparing an answer…
          </p>
        )}
        {state.status === "error" && (
          <p role="alert" className="text-sm text-destructive">
            {state.message}
          </p>
        )}
        {state.status === "success" && (
          <div
            role="status"
            className="space-y-3 rounded-xl bg-primary/5 p-4 text-sm leading-6"
          >
            <p className="whitespace-pre-wrap">{state.result.answer}</p>
            {state.result.sources.length > 0 && (
              <ul aria-label="Answer sources" className="space-y-2">
                {state.result.sources.map((source) => (
                  <li key={source.id}>
                    <a
                      className="text-primary underline underline-offset-2"
                      href={source.url}
                      target="_blank"
                      rel="noopener noreferrer"
                    >
                      [{source.id}] {source.restaurant_name} —{" "}
                      {source.meal_name}
                    </a>
                    <span className="ml-2 text-muted-foreground">
                      {displayDate(source.date)}
                    </span>
                  </li>
                ))}
              </ul>
            )}
          </div>
        )}
        <p className="text-xs leading-5 text-muted-foreground">
          Answers use retrieved excerpts, not a complete restaurant search. They
          ignore the filters above. Always verify allergens and availability
          with the restaurant.
        </p>
      </div>
    </details>
  );
}
