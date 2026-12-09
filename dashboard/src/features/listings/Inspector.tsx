import { motion, useReducedMotion } from "motion/react";
import { useState, type ReactNode } from "react";
import { catLabel, FACET_LABEL, fmtFacet, pct, SOURCE_LABEL, type Example, type Results } from "../../shared/data";
import { EmptyState, Section } from "../../shared/ui";
import "./inspector.css";

/** Mark every piece of evidence the resolver used inside the seller's own words. */
function marked(text: string, evidence: string[]): ReactNode {
  const spans: [number, number][] = [];
  const low = text.toLowerCase();
  for (const e of evidence) {
    const k = e.trim().toLowerCase();
    if (!k) continue;
    let at = low.indexOf(k);
    while (at >= 0) { spans.push([at, at + k.length]); at = low.indexOf(k, at + k.length); }
  }
  spans.sort((a, b) => a[0] - b[0]);
  const out: ReactNode[] = [];
  let pos = 0;
  spans.forEach(([s, e], i) => {
    if (s < pos) return;
    out.push(text.slice(pos, s));
    out.push(<mark key={i}>{text.slice(s, e)}</mark>);
    pos = e;
  });
  out.push(text.slice(pos));
  return out;
}

function Card({ ex }: { ex: Example }) {
  const reduce = useReducedMotion();
  const r = ex.resolved;
  const evidence = [...Object.values(r.facets).flatMap((f) => f.evidence), ...r.open.flatMap((o) => o.evidence)];
  const catOk = r.category.code === ex.truth.category;
  const rows = Object.keys(ex.truth.facets).filter((k) => k in r.facets || r.open.some((o) => o.facet === k) || r.missing.includes(k));
  return (
    <article className="card" aria-label="Resolved listing">
      <div className="raw">
        <p className="eyebrowless">What the seller wrote <span className="lang mono">{ex.language}</span></p>
        <p className="raw-title">{marked(ex.title, evidence)}</p>
        {ex.description ? <p className="raw-desc">{marked(ex.description.replaceAll(" | ", " · "), evidence)}</p>
          : <p className="raw-desc raw-none">No description.</p>}
        <p className="raw-meta">Seller filed it under <b>{catLabel(ex.seller_category)}</b></p>
      </div>
      <div className="spec">
        <div className={`spec-cat ${catOk ? "ok" : "bad"}`}>
          <span>Category</span>
          <b>{catLabel(r.category.code)}</b>
          <span className="mono num">{pct(r.category.confidence)}</span>
          <span className="verdict">{catOk ? "right" : `truth: ${catLabel(ex.truth.category)}`}</span>
        </div>
        <ul className="facets">
          {rows.map((k, i) => {
            const f = r.facets[k];
            const open = r.open.find((o) => o.facet === k);
            const truth = ex.truth.facets[k];
            const right = f && String(f.value) === String(truth);
            return (
              <motion.li key={k} initial={reduce ? false : { opacity: 0, y: 6 }} animate={{ opacity: 1, y: 0 }}
                transition={{ duration: 0.2, delay: reduce ? 0 : i * 0.04, ease: [0.2, 0, 0, 1] }}
                className={f ? (right ? "f-ok" : "f-bad") : open ? "f-open" : "f-missing"}>
                <span className="f-name">{FACET_LABEL[k] ?? k}</span>
                <span className="f-value mono">{f ? fmtFacet(k, f.value) : open ? "open" : "missing"}</span>
                <span className="f-src">
                  {f ? <i className={`src src-${f.source}`}>{SOURCE_LABEL[f.source] ?? f.source}</i>
                    : open ? <i className="src src-open">to a reviewer</i> : <i className="src src-missing">ask the seller</i>}
                </span>
                <span className="f-truth mono">{f && !right ? `truth ${fmtFacet(k, truth)}` : ""}</span>
              </motion.li>
            );
          })}
        </ul>
        <p className="route">Next: <b>{r.route === "publish" ? "publish now" : "LLM reader, then publish what it can ground"}</b>
          {r.missing.length > 0 && <>; ask the seller for {r.missing.map((m) => (FACET_LABEL[m] ?? m).toLowerCase()).join(", ")}</>}</p>
      </div>
    </article>
  );
}

export function Inspector({ data }: { data: Results }) {
  const [i, setI] = useState(0);
  const ex = data.examples;
  if (!ex.length) return <EmptyState title="No example listings">Run <code>scr export</code> to resolve a sample of listings.</EmptyState>;
  const cur = ex[Math.min(i, ex.length - 1)]!;
  return (
    <Section title="One listing at a time"
      lede={<>Listings from the {data.split === "heldout" ? "held-out" : "dev"} world, resolved by the service's small models. Highlighted words are the evidence for each published value. Anything the small models are unsure of goes to the LLM, and is published only if the LLM's value can be found in these words or the photo.</>}>
      <div className="inspector">
        <nav className="picker" aria-label="Example listings">
          {ex.map((e, k) => (
            <button key={k} className={k === i ? "pick pick-on" : "pick"} aria-current={k === i ? "true" : undefined} onClick={() => setI(k)}>
              <span className="pick-cat">{catLabel(e.truth.category)}</span>
              <span className="pick-title">{e.title}</span>
            </button>
          ))}
        </nav>
        <Card key={i} ex={cur} />
      </div>
    </Section>
  );
}
