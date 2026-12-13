import { Header } from "@/components/Header";
import { MenuSummarizer } from "@/components/MenuSummarizer";
import { pragueToday } from "@/lib/dates";

export const dynamic = "force-dynamic";

export default function Home() {
  return (
    <div className="mx-auto min-h-screen max-w-4xl px-5 pt-14 pb-10 sm:px-8 sm:pt-24">
      <Header />
      <main id="main" className="mt-8 sm:mt-10">
        <MenuSummarizer initialDate={pragueToday()} />
      </main>
    </div>
  );
}
