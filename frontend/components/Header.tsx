import { Utensils } from "lucide-react";

export function Header() {
  return (
    <header>
      <div className="mb-5 inline-flex size-10 items-center justify-center rounded-xl bg-muted">
        <Utensils className="size-5" aria-hidden="true" />
      </div>
      <h1 className="text-2xl font-semibold tracking-tight sm:text-3xl">
        Restaurant Menu Summarizer
      </h1>
      <p className="mt-3 text-sm text-muted-foreground">
        Paste a restaurant menu link to see its daily dishes.
      </p>
    </header>
  );
}
