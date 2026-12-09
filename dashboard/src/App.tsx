import { AnimatePresence, motion, useReducedMotion } from "motion/react";
import { useState } from "react";
import { Designs } from "./features/designs/Designs";
import { Inspector } from "./features/listings/Inspector";
import { Matching } from "./features/matching/Matching";
import { Weekly } from "./features/weekly/Weekly";
import { useJson, type Results } from "./shared/data";
import { EmptyState, ErrorState, Skeleton } from "./shared/ui";
import "./app.css";

const VIEWS = [
  { id: "listings", label: "Listings" },
  { id: "designs", label: "Designs compared" },
  { id: "matching", label: "Duplicate offers" },
  { id: "weekly", label: "Weeks and claims" },
] as const;
type View = (typeof VIEWS)[number]["id"];

export function App() {
  const [view, setView] = useState<View>("listings");
  const reduce = useReducedMotion();
  const res = useJson<Results>("./data/results.json", (d) => !d.results?.designs);
  const body = () => {
    if (res.state === "loading") return <Skeleton rows={7} label="Loading study results" />;
    if (res.state === "error") return <ErrorState message={res.message} onRetry={res.retry} />;
    if (res.state === "empty") return <EmptyState title="No results yet">Run <code>scr dev</code> and <code>scr export</code> to fill the dashboard.</EmptyState>;
    const d = res.data;
    if (view === "designs") return <Designs data={d} />;
    if (view === "matching") return <Matching data={d} />;
    if (view === "weekly") return <Weekly data={d} />;
    return <Inspector data={d} />;
  };
  return (
    <div className="shell">
      <header className="top">
        <div className="brand">
          <h1>Catalogue resolver</h1>
          <p>Seller listings in, filter values and product pages out.{res.state === "ready" && <> Results from the <b>{res.data.split === "heldout" ? "held-out" : "dev"}</b> world.</>}</p>
        </div>
        <nav aria-label="Views" className="tabs">
          {VIEWS.map((v) => (
            <button key={v.id} className={view === v.id ? "tab tab-on" : "tab"} aria-current={view === v.id ? "page" : undefined} onClick={() => setView(v.id)}>{v.label}</button>
          ))}
        </nav>
      </header>
      <main className="main">
        <AnimatePresence mode="wait">
          <motion.div key={view} initial={reduce ? false : { opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }}
            exit={reduce ? undefined : { opacity: 0, transition: { duration: 0.12 } }} transition={{ duration: 0.25, ease: [0.2, 0, 0, 1] }}>
            {body()}
          </motion.div>
        </AnimatePresence>
      </main>
      <footer className="foot">A simulated marketplace with known truth; the service code is real. Every number comes from <code>results/</code>.</footer>
    </div>
  );
}
