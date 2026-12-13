import { Utensils } from "lucide-react";

export function Header() {
  return (
    <header>
      <div className="mb-12 flex items-center gap-2.5 text-sm font-semibold text-primary">
        <span className="rounded-lg border border-primary/15 bg-primary/5 p-2">
          <Utensils className="size-4" aria-hidden="true" />
        </span>
        <span>Restaurant Menu Summarizer</span>
      </div>
      <div className="mx-auto max-w-2xl text-center">
        <p className="mb-4 text-xs font-semibold tracking-[0.16em] text-primary uppercase">
          From website to daily menu
        </p>
        <h1 className="text-3xl leading-tight font-semibold tracking-tight sm:text-5xl">
          The menu, made simple.
        </h1>
        <p className="mx-auto mt-5 max-w-xl text-base leading-7 text-muted-foreground">
          Paste a restaurant menu link to extract its daily dishes.
          <br className="hidden sm:block" /> Add a budget or exclude allergens
          to narrow the results.
        </p>
      </div>
    </header>
  );
}
