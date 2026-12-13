import { Info } from "lucide-react";
import { MenuTable } from "@/components/MenuTable";
import { ALLERGENS } from "@/lib/allergens";
import { displayDate } from "@/lib/dates";
import type { RestaurantMenu } from "@/types/menu";

export function MenuResults({ menu }: { menu: RestaurantMenu }) {
  return (
    <section aria-label="Menu results" className="space-y-5">
      <div className="flex flex-wrap items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="mb-1.5 text-xs font-semibold tracking-wider text-primary uppercase">
            Served from the source
          </p>
          <h2 className="font-serif text-3xl break-words sm:text-4xl">
            {menu.restaurant_name || "Restaurant name unavailable"}
          </h2>
          <p className="mt-2 text-sm text-muted-foreground">
            <span lang="cs">{menu.day_of_week}</span> · {displayDate(menu.date)}
          </p>
        </div>
        {menu.menu_items.length > 0 && (
          <span className="rounded-full border border-primary/15 bg-primary/5 px-3 py-1 text-xs font-medium text-primary">
            {menu.menu_items.length}{" "}
            {menu.menu_items.length === 1 ? "item" : "items"}
          </span>
        )}
      </div>

      {!menu.daily_menu ? (
        <div className="rounded-xl border bg-white p-6">
          <h3 className="font-semibold">No daily menu detected</h3>
          <p className="mt-2 text-sm leading-6 text-muted-foreground">
            We couldn’t extract a daily menu for this date. Check the URL and
            date. The menu may be missing, or the page may use content this app
            cannot read.
          </p>
        </div>
      ) : menu.menu_items.length === 0 ? (
        <div className="rounded-xl border border-amber-200 bg-amber-50/60 p-6">
          <h3 className="font-semibold">No meals match your filters</h3>
          <p className="mt-2 text-sm leading-6 text-muted-foreground">
            A daily menu was extracted, but nothing matched the selected
            filters. Adjust the budget or exclusions and submit again.
            Unavailable price or allergen information can also exclude a meal.
          </p>
        </div>
      ) : (
        <div className="overflow-hidden border border-foreground/20 bg-[#fffcf5] p-1 sm:p-2">
          <MenuTable items={menu.menu_items} />
        </div>
      )}

      <p className="flex items-start gap-2 rounded-lg bg-primary/5 p-4 text-xs leading-5 text-muted-foreground">
        <Info
          className="mt-0.5 size-4 shrink-0 text-primary"
          aria-hidden="true"
        />
        <span>
          AI extraction can miss details. Always verify allergens, prices and
          availability with the restaurant. “None listed” does not guarantee an
          allergen-free meal.
        </span>
      </p>
      {menu.menu_items.length > 0 && (
        <details className="rounded-lg border bg-white px-4 py-3 text-xs text-muted-foreground">
          <summary className="cursor-pointer font-medium">
            Allergen number guide
          </summary>
          <ul className="mt-3 grid gap-x-6 gap-y-2 sm:grid-cols-2">
            {ALLERGENS.map((a) => (
              <li key={a.id}>
                {a.id}. {a.name}
              </li>
            ))}
          </ul>
        </details>
      )}
    </section>
  );
}
