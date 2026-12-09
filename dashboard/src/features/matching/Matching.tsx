import { pct, type Results } from "../../shared/data";
import { Figure, Meter, Section } from "../../shared/ui";
import "../designs/designs.css";

const ORDER = ["gtin_only", "title_similarity", "classifier", "resolver"];

export function Matching({ data }: { data: Results }) {
  const M = data.results.matching;
  const r = M.resolver!, g = M.gtin_only!, c = M.classifier!;
  const maxMix = Math.max(...ORDER.map((d) => M[d]!.new_listings_in_mixed_clusters_per_1k));
  return (
    <Section title="Same product, one page"
      lede="Thousands of sellers list the same drill. Merged, they share one page, one set of reviews and filter values, and a price comparison. Merged wrongly, a customer who ordered the 4.0 Ah kit gets the 2.0 Ah one.">
      <div className="figures">
        <Figure value={pct(r.attached_to_existing_page)} label={<>of new listings attached to their existing page; GTIN matching manages {pct(g.attached_to_existing_page)}</>} tone="good" />
        <Figure value={pct(r.precision)} label="of the resolver's merges are right (pairwise)" />
        <Figure value={`${Math.round(c.new_listings_in_mixed_clusters_per_1k)} → ${Math.round(r.new_listings_in_mixed_clusters_per_1k)}`} label="new listings per 1,000 in a cluster mixing products, without and with the guards" tone="good" />
        <Figure value={`${r.held_as_variant.toLocaleString("en-GB")}`} label="high-scoring pairs held back because the listing could be either variant" />
      </div>
      <div className="dtable" role="table" aria-label="Matching designs compared">
        <div className="drow dhead" role="row">
          <span role="columnheader">Matching</span><span role="columnheader">Attached to existing page</span>
          <span role="columnheader">In mixed clusters per 1,000</span><span role="columnheader">Pair review hours</span>
        </div>
        {ORDER.map((d) => {
          const x = M[d]!;
          const hi = d === "resolver";
          return (
            <div key={d} className={`drow ${hi ? "drow-hi" : ""}`} role="row">
              <span role="cell" className="dname">{data.match_names[d]}</span>
              <span role="cell" className="dcell"><Meter value={x.attached_to_existing_page} max={1} tone={hi ? "hi" : "base"} label={`${data.match_names[d]} attached ${pct(x.attached_to_existing_page)}`} /><b className="num">{pct(x.attached_to_existing_page, 1)}</b></span>
              <span role="cell" className="dcell"><Meter value={x.new_listings_in_mixed_clusters_per_1k} max={maxMix} tone="bad" label={`${data.match_names[d]} mixed ${x.new_listings_in_mixed_clusters_per_1k}`} /><b className="num">{Math.round(x.new_listings_in_mixed_clusters_per_1k)}</b></span>
              <span role="cell" className="dcell"><span /><b className="num">{x.review_hours.toFixed(1)} h</b></span>
            </div>
          );
        })}
      </div>
      <p className="note">Title similarity alone merges whole brands: titles such as “Precisa Wasserwaage” are identical across different products. GTIN matching is precise until a seller copies a sibling variant's GTIN. The resolver's guards are code: conflicting facets never merge, and a listing that cannot be told apart from a sibling variant goes to a reviewer.</p>
    </Section>
  );
}
