import { Header } from "@/components/Header";
import { MenuSummarizer } from "@/components/MenuSummarizer";
import { pragueToday } from "@/lib/dates";

// Compute today's Prague date for each page request, not at build time.
export const dynamic = "force-dynamic";

export default function Home() {
  return (
    <div className="mx-auto min-h-screen max-w-6xl px-4 py-6 sm:px-10 sm:py-9">
      <Header />
      <main id="main" className="mt-3 sm:mt-5">
        <MenuSummarizer initialDate={pragueToday()} />
      </main>
      <footer className="mt-14 flex flex-col gap-3 border-t border-foreground/25 py-6 text-xs leading-5 text-muted-foreground sm:flex-row sm:items-center sm:justify-between">
        <p className="font-serif text-xl italic text-foreground">
          Made for the lunch break.
        </p>
        <p>Always confirm menu details with the restaurant.</p>
      </footer>
    </div>
  );
}
