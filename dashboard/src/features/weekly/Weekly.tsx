import { eur, pct, type Results } from "../../shared/data";
import { Section } from "../../shared/ui";
import "./weekly.css";

function Lines({ data }: { data: Results }) {
  const W = 760, H = 260, L = 56, R = 150, T = 16, B = 34;
  const wk = data.results.weekly;
  const series = [
    { key: "cascade", label: "retrained weekly", colour: "var(--teal)" },
    { key: "cascade_frozen", label: "never retrained", colour: "var(--slate)" },
  ].map((s) => ({ ...s, pts: wk[s.key]!.filter((r) => r.cohort === "importer").map((r) => [r.week, r.category_accuracy] as const) }));
  const xs = series.flatMap((s) => s.pts.map((p) => p[0]));
  const ys = series.flatMap((s) => s.pts.map((p) => p[1]));
  const x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys) - 0.005, y1 = Math.max(...ys) + 0.005;
  const X = (v: number) => L + ((v - x0) / Math.max(1, x1 - x0)) * (W - L - R);
  const Y = (v: number) => T + (1 - (v - y0) / (y1 - y0)) * (H - T - B);
  const ticks = [0, 1, 2, 3, 4].map((k) => y0 + ((y1 - y0) * k) / 4);
  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="lines" role="img" aria-label="Category accuracy on the bulk importers' listings by week, retrained weekly against never retrained">
      {ticks.map((t) => <g key={t}><line x1={L} x2={W - R} y1={Y(t)} y2={Y(t)} className="grid" /><text x={L - 8} y={Y(t) + 4} textAnchor="end" className="axis">{pct(t, 1)}</text></g>)}
      {Array.from({ length: x1 - x0 + 1 }, (_, k) => x0 + k).map((w) => <text key={w} x={X(w)} y={H - 10} textAnchor="middle" className="axis">week {w}</text>)}
      {series.map((s) => (
        <g key={s.key}>
          <path d={s.pts.map((p, k) => `${k ? "L" : "M"}${X(p[0]).toFixed(1)},${Y(p[1]).toFixed(1)}`).join(" ")} fill="none" stroke={s.colour} strokeWidth={2.5} />
          {s.pts.map((p) => <circle key={p[0]} cx={X(p[0])} cy={Y(p[1])} r={4} fill={s.colour}><title>{`${s.label}, week ${p[0]}: ${pct(p[1], 1)}`}</title></circle>)}
          <text x={X(s.pts[s.pts.length - 1]![0]) + 10} y={Y(s.pts[s.pts.length - 1]![1]) + 4} className="lab" fill={s.colour}>{s.label}</text>
        </g>
      ))}
    </svg>
  );
}

export function Weekly({ data }: { data: Results }) {
  const fw = data.results.flywheel;
  const sweep = Object.entries(data.results.sweep).sort((a, b) => Number(a[0]) - Number(b[0]));
  const cl = data.claims;
  return (
    <>
      <Section title="New sellers, learned in weeks"
        lede={<>In week {data.results.wave_week}, bulk importers arrive writing “AKKU-BS 18V 5000MAH” in capitals. The small models retrain each week on what reviewers resolved and on listings where the small model and the LLM agreed and every value is grounded. In the last two weeks, retraining handles {pct(fw.importer_auto_share_last_two_weeks.cascade!)} of the importers' listings with no LLM and no person, against {pct(fw.importer_auto_share_last_two_weeks.cascade_frozen!)} for a model that was never retrained.</>}>
        <div className="chartcard"><Lines data={data} /></div>
      </Section>
      <Section title="How many reviewer hours"
        lede="After grounding, people only settle disagreements. Hours beyond the first few buy almost nothing; they are better spent on duplicate pairs.">
        <table className="t">
          <thead><tr><th>Reviewer hours a week</th><th>Fully findable</th><th>Wrong values per 1,000</th><th>Cost per 1,000</th></tr></thead>
          <tbody>{sweep.map(([h, v]) => <tr key={h}><td className="num">{h}</td><td className="num">{pct(v.findable_share, 1)}</td><td className="num">{Math.round(v.wrong_values_per_1k)}</td><td className="num">{eur(v.cost_per_1k_eur)}</td></tr>)}</tbody>
        </table>
      </Section>
      {cl && (
        <Section title="Pre-registered claims" lede={<>Written after the dev world, committed before the held-out world was run once. {cl.held} of {cl.total} hold on the {data.split === "heldout" ? "held-out" : "dev"} world.</>}>
          <ul className="claims">
            {cl.claims.map((c) => <li key={c.id} className={c.holds ? "c-ok" : "c-no"}><b>{c.holds ? "Holds" : "Fails"}</b><span>{c.text}</span></li>)}
          </ul>
        </Section>
      )}
    </>
  );
}
