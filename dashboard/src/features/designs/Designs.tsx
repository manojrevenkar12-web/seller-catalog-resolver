import { eur, pct, type Results } from "../../shared/data";
import { Figure, Meter, Section } from "../../shared/ui";
import "./designs.css";

const ORDER = ["seller_rules", "small_only", "llm_all", "cascade", "cascade_no_grounding", "cascade_frozen", "resolver"];

export function Designs({ data }: { data: Results }) {
  const D = data.results.designs;
  const maxWrong = Math.max(...ORDER.map((d) => D[d]!.wrong_values_per_1k));
  const maxCost = Math.max(...ORDER.map((d) => D[d]!.cost_per_1k_eur));
  const res = D.resolver!, llm = D.llm_all!, rules = D.seller_rules!;
  return (
    <Section title="Every design, the same listings"
      lede={<>{data.results.stream_listings.toLocaleString("en-GB")} new listings over {data.results.weeks} weeks. A listing is <b>fully findable</b> when it is in the right category and every key filter value is right: the listing a customer filtering by voltage and battery actually finds. Only {pct(data.results.readable_share)} of listings carry every key fact in their text or photo.</>}>
      <div className="figures">
        <Figure value={pct(res.findable_share)} label="of new listings fully findable with the resolver" tone="good" />
        <Figure value={pct(rules.findable_share)} label="with the seller's own category and rules" />
        <Figure value={`${Math.round(llm.wrong_values_per_1k)}`} label="wrong filter values per 1,000 listings when the LLM reads everything" tone="bad" />
        <Figure value={eur(D.cascade!.cost_per_1k_eur)} label={<>per 1,000 listings for the cascade, against {eur(llm.cost_per_1k_eur)} for the LLM on everything</>} />
      </div>
      <div className="dtable" role="table" aria-label="Designs compared">
        <div className="drow dhead" role="row">
          <span role="columnheader">Design</span><span role="columnheader">Fully findable</span>
          <span role="columnheader">Wrong values per 1,000</span><span role="columnheader">Cost per 1,000</span>
        </div>
        {ORDER.map((d) => {
          const x = D[d]!;
          const hi = d === "resolver" || d === "cascade";
          return (
            <div key={d} className={`drow ${hi ? "drow-hi" : ""}`} role="row">
              <span role="cell" className="dname">{data.names[d]}</span>
              <span role="cell" className="dcell"><Meter value={x.findable_share} max={1} tone={hi ? "hi" : "base"} label={`${data.names[d]} fully findable ${pct(x.findable_share, 1)}`} /><b className="num">{pct(x.findable_share, 1)}</b></span>
              <span role="cell" className="dcell"><Meter value={x.wrong_values_per_1k} max={maxWrong} tone="bad" label={`${data.names[d]} wrong values ${x.wrong_values_per_1k}`} /><b className="num">{Math.round(x.wrong_values_per_1k)}</b></span>
              <span role="cell" className="dcell"><Meter value={x.cost_per_1k_eur} max={maxCost} label={`${data.names[d]} cost ${eur(x.cost_per_1k_eur)}`} /><b className="num">{eur(x.cost_per_1k_eur)}</b></span>
            </div>
          );
        })}
      </div>
      <p className="note">The resolver's cost includes pair review for matching duplicates. Trusting the LLM's values without checking them against the text (“reader trusted”) is the single change that most raises wrong values.</p>
    </Section>
  );
}
