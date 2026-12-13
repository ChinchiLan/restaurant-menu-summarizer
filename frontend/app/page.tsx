import { Header } from "@/components/Header";
import { MenuSummarizer } from "@/components/MenuSummarizer";
import { pragueToday } from "@/lib/dates";

// Compute today's Prague date for each page request, not at build time.
export const dynamic = "force-dynamic";

export default function Home() {
  return (
    <div className="mx-auto min-h-screen max-w-5xl px-4 py-8 sm:px-8 sm:py-12">
      <Header />
      <main id="main" className="mt-10 sm:mt-14">
        <MenuSummarizer initialDate={pragueToday()} />
      </main>
      <footer className="mt-12 border-t py-6 text-center text-xs leading-5 text-muted-foreground">
        A clearer view of the daily menu. Always confirm details with the
        restaurant.
      </footer>
    </div>
  );
}
