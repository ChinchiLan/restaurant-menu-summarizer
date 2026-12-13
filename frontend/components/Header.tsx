import { Utensils } from "lucide-react";

export function Header() {
  return (
    <header className="text-center">
      <div className="mb-5 inline-flex size-11 items-center justify-center rounded-2xl bg-primary/10 text-primary">
        <Utensils className="size-5" aria-hidden="true" />
      </div>
      <h1 className="text-2xl font-semibold tracking-tight sm:text-4xl">
        Restaurant Menu Summarizer
      </h1>
      <p className="mt-3 text-sm text-muted-foreground">
        Paste a restaurant menu link to see its daily dishes.
      </p>
    </header>
  );
}
