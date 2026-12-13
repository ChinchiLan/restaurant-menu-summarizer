"use client";

import { useState, type FormEvent } from "react";
import { ArrowRight } from "lucide-react";
import { AllergenSelector } from "@/components/AllergenSelector";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { summarizeRequestSchema } from "@/lib/validation";
import type { SummarizeRequest } from "@/types/menu";

interface Props {
  initialDate: string;
  loading: boolean;
  onSubmit: (request: SummarizeRequest) => void;
}

export function MenuForm({ initialDate, loading, onSubmit }: Props) {
  const [url, setUrl] = useState("");
  const [date, setDate] = useState(initialDate);
  const [price, setPrice] = useState("");
  const [allergens, setAllergens] = useState<number[]>([]);
  const [errors, setErrors] = useState<Record<string, string>>({});

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (loading) return;
    const preferences = {
      ...(price.trim() ? { price: Number(price) } : {}),
      ...(allergens.length ? { allergens } : {}),
    };
    const input = summarizeRequestSchema.safeParse({
      url,
      date,
      ...(Object.keys(preferences).length ? { preferences } : {}),
    });
    if (!input.success) {
      const issues: Record<string, string> = {};
      for (const issue of input.error.issues) {
        const field =
          issue.path[0] === "preferences" ? "price" : String(issue.path[0]);
        issues[field] ??=
          field === "price"
            ? "Enter a maximum price greater than zero."
            : issue.message;
      }
      setErrors(issues);
      const field = Object.keys(issues)[0];
      document.getElementById(field)?.focus();
      return;
    }
    setErrors({});
    onSubmit(input.data);
  }

  return (
    <form onSubmit={submit} noValidate className="space-y-4">
      <fieldset disabled={loading} className="space-y-4">
        <div>
          <Label htmlFor="url" className="sr-only">
            Restaurant menu URL
          </Label>
          <div className="flex items-center gap-2 rounded-2xl border border-border bg-white p-2 shadow-[0_3px_16px_-8px_#4b6c9933] focus-within:ring-2 focus-within:ring-ring/40">
            <Input
              id="url"
              name="url"
              type="url"
              inputMode="url"
              autoComplete="url"
              required
              maxLength={2048}
              placeholder="Paste a menu link…"
              value={url}
              onChange={(event) => setUrl(event.target.value)}
              aria-invalid={Boolean(errors.url)}
              aria-describedby={errors.url ? "url-error" : "url-help"}
              className="h-12 flex-1 border-0 bg-transparent px-3 shadow-none focus-visible:ring-0"
            />
            <Button
              type="submit"
              disabled={loading}
              aria-label={loading ? "Extracting menu…" : "Summarize menu"}
              className="h-11 shrink-0 rounded-xl px-4 sm:px-5"
            >
              <span className="hidden sm:inline">
                {loading ? "Extracting menu…" : "Summarize menu"}
              </span>
              <ArrowRight className="size-5" aria-hidden="true" />
            </Button>
          </div>
          <p id="url-help" className="sr-only">
            Required. Link directly to a page containing menu text.
          </p>
          {errors.url && (
            <p
              id="url-error"
              role="alert"
              className="mt-2 text-sm text-destructive"
            >
              {errors.url}
            </p>
          )}
        </div>

        <div className="grid grid-cols-2 items-start gap-2 sm:flex sm:flex-wrap sm:justify-center">
          <div className="min-w-0">
            <Label htmlFor="date" className="sr-only">
              Menu date
            </Label>
            <Input
              id="date"
              name="date"
              type="date"
              required
              value={date}
              onChange={(event) => setDate(event.target.value)}
              aria-invalid={Boolean(errors.date)}
              aria-describedby={errors.date ? "date-error" : "date-help"}
              className="h-10 w-full rounded-full border-transparent bg-muted px-3 text-sm shadow-none sm:w-40"
            />
            <p id="date-help" className="sr-only">
              Required. Defaults to today in Prague; choose a date on the menu.
            </p>
            {errors.date && (
              <p
                id="date-error"
                role="alert"
                className="mt-2 text-sm text-destructive"
              >
                {errors.date}
              </p>
            )}
          </div>
          <div className="min-w-0">
            <Label htmlFor="price" className="sr-only">
              Maximum price (optional, CZK)
            </Label>
            <div className="relative">
              <Input
                id="price"
                name="price"
                type="number"
                min="0.01"
                step="0.01"
                inputMode="decimal"
                placeholder="Max. price"
                value={price}
                onChange={(event) => setPrice(event.target.value)}
                aria-invalid={Boolean(errors.price)}
                aria-describedby={errors.price ? "price-error" : undefined}
                className="h-10 w-full rounded-full border-transparent bg-muted pr-12 pl-4 text-sm shadow-none sm:w-40"
              />
              <span className="pointer-events-none absolute top-3 right-4 text-xs text-muted-foreground">
                CZK
              </span>
            </div>
            {errors.price && (
              <p
                id="price-error"
                role="alert"
                className="mt-2 text-sm text-destructive"
              >
                {errors.price}
              </p>
            )}
          </div>
          <div className="col-span-2 sm:min-w-48">
            <AllergenSelector
              selected={allergens}
              onChange={setAllergens}
              disabled={loading}
            />
          </div>
        </div>
        <p className="text-center text-xs text-muted-foreground">
          URL and date required. Budget and allergens optional.
        </p>
        {(price || allergens.length > 0) && (
          <p className="text-center text-xs leading-5 text-muted-foreground">
            Meals with unavailable prices or allergen details may be excluded by
            your filters.
          </p>
        )}
      </fieldset>
    </form>
  );
}
