import { Leaf, Utensils } from "lucide-react";

export function Header() {
  return (
    <header>
      <div className="flex items-center justify-between gap-5 border-b border-foreground/25 pb-5">
        <div className="flex items-center gap-3 text-xs font-semibold tracking-wide sm:text-sm">
          <span className="flex size-10 shrink-0 items-center justify-center rounded-full border border-foreground/25">
            <Utensils className="size-4" aria-hidden="true" />
          </span>
          <span className="max-w-44 sm:max-w-none">
            Restaurant Menu Summarizer
          </span>
        </div>
        <span className="hidden text-[10px] tracking-[0.18em] text-muted-foreground uppercase sm:block">
          For the everyday lunch ritual
        </span>
        <Leaf className="size-5 shrink-0 text-[#596341]" aria-hidden="true" />
      </div>
      <div className="relative grid items-center gap-8 pt-12 pb-9 sm:pt-16 lg:grid-cols-[1fr_auto] lg:gap-16">
        <div>
          <p className="mb-5 flex items-center gap-3 text-[10px] font-semibold tracking-[0.2em] text-primary uppercase sm:text-xs">
            <span className="h-px w-8 bg-primary" aria-hidden="true" /> Fresh
            from the restaurant’s website
          </p>
          <h1 className="max-w-3xl font-serif text-[clamp(3.2rem,7.8vw,6.6rem)] leading-[0.98] font-normal tracking-[-0.055em]">
            The menu, <br />
            <span className="font-normal italic text-[#505d3b]">
              made simple.
            </span>
          </h1>
          <p className="mt-6 max-w-md text-sm leading-7 text-muted-foreground sm:text-base">
            Less scrolling. More time for lunch. Bring a restaurant’s daily menu
            to the table, with a budget and allergens that work for you.
          </p>
        </div>
        <div
          className="hidden rotate-6 rounded-full border border-primary/45 p-2 lg:block"
          aria-hidden="true"
        >
          <div className="flex size-40 flex-col items-center justify-center rounded-full border border-dashed border-primary/45 text-center text-primary">
            <span className="text-[9px] tracking-[0.2em] uppercase">
              The daily ritual
            </span>
            <span className="my-2 font-serif text-4xl italic">À table.</span>
            <span className="text-[9px] tracking-[0.16em] uppercase">
              Good food. Less fuss.
            </span>
          </div>
        </div>
      </div>
    </header>
  );
}
