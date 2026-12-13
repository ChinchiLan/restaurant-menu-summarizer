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
    <form
      onSubmit={submit}
      noValidate
      className="relative border border-foreground/20 bg-[#fffcf5] p-5 shadow-[6px_6px_0_0_#e5dbc6] sm:p-8"
    >
      <div className="mb-7 flex flex-wrap items-baseline justify-between gap-2 border-b border-dashed border-foreground/25 pb-5">
        <h2 className="font-serif text-2xl sm:text-3xl">Find the daily menu</h2>
        <p className="text-[10px] tracking-wider text-muted-foreground uppercase">
          URL and date are required
        </p>
      </div>
      <fieldset disabled={loading} className="space-y-6">
        <div className="space-y-2.5">
          <Label htmlFor="url">
            Restaurant menu URL <span aria-hidden="true">*</span>
          </Label>
          <Input
            id="url"
            name="url"
            type="url"
            inputMode="url"
            autoComplete="url"
            required
            maxLength={2048}
            placeholder="https://restaurant.cz/poledni-menu"
            value={url}
            onChange={(event) => setUrl(event.target.value)}
            aria-invalid={Boolean(errors.url)}
            aria-describedby={`url-help${errors.url ? " url-error" : ""}`}
            className="h-12 rounded-sm bg-background/35 shadow-none"
          />
          <p id="url-help" className="text-xs leading-5 text-muted-foreground">
            Link directly to a page with menu text. Menus loaded by scripts,
            images or PDFs may not be readable.
          </p>
          {errors.url && (
            <p id="url-error" role="alert" className="text-sm text-destructive">
              {errors.url}
            </p>
          )}
        </div>
        <div className="grid gap-6 sm:grid-cols-2">
          <div className="space-y-2.5">
            <Label htmlFor="date">
              Menu date <span aria-hidden="true">*</span>
            </Label>
            <Input
              id="date"
              name="date"
              type="date"
              required
              value={date}
              onChange={(event) => setDate(event.target.value)}
              aria-invalid={Boolean(errors.date)}
              aria-describedby={`date-help${errors.date ? " date-error" : ""}`}
              className="h-11 rounded-sm bg-background/35 shadow-none"
            />
            <p
              id="date-help"
              className="text-xs leading-5 text-muted-foreground"
            >
              Defaults to today in Prague. Choose a date listed on the page.
            </p>
            {errors.date && (
              <p
                id="date-error"
                role="alert"
                className="text-sm text-destructive"
              >
                {errors.date}
              </p>
            )}
          </div>
          <div className="space-y-2.5">
            <Label htmlFor="price">
              Maximum price{" "}
              <span className="font-normal text-muted-foreground">
                Optional
              </span>
            </Label>
            <div className="relative">
              <Input
                id="price"
                name="price"
                type="number"
                min="0.01"
                step="0.01"
                inputMode="decimal"
                placeholder="No limit"
                value={price}
                onChange={(event) => setPrice(event.target.value)}
                aria-invalid={Boolean(errors.price)}
                aria-describedby={`price-help${errors.price ? " price-error" : ""}`}
                className="h-11 rounded-sm bg-background/35 pr-14 shadow-none"
              />
              <span className="pointer-events-none absolute top-3 right-3 text-sm text-muted-foreground">
                CZK
              </span>
            </div>
            <p
              id="price-help"
              className="text-xs leading-5 text-muted-foreground"
            >
              Per item. Meals without a listed price won’t match a budget.
            </p>
            {errors.price && (
              <p
                id="price-error"
                role="alert"
                className="text-sm text-destructive"
              >
                {errors.price}
              </p>
            )}
          </div>
        </div>
        <AllergenSelector
          selected={allergens}
          onChange={setAllergens}
          disabled={loading}
        />
        <div className="border-t pt-6">
          <Button
            type="submit"
            disabled={loading}
            className="h-12 w-full rounded-sm text-base tracking-wide sm:text-sm"
          >
            {loading ? "Extracting menu…" : "Summarize menu"}
            {!loading && <ArrowRight className="size-4" aria-hidden="true" />}
          </Button>
          <p className="mt-3 text-center text-xs text-muted-foreground">
            Extraction may take up to 90 seconds.
          </p>
        </div>
      </fieldset>
    </form>
  );
}
