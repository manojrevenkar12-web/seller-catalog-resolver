"""Generate README.md and docs/charts/*.svg from results/. Never edit README.md by hand: edit docs/README.template.md."""
from __future__ import annotations

import json
from pathlib import Path

NAMES = {
    "seller_rules": "Seller's category + rules",
    "small_only": "Small models only",
    "llm_all": "LLM/VLM on every listing",
    "cascade": "Cascade",
    "cascade_no_grounding": "Cascade, reader trusted",
    "cascade_no_reviewers": "Cascade, no reviewers",
    "cascade_frozen": "Cascade, never retrained",
    "resolver": "Resolver (cascade + matching)",
}
MATCH_NAMES = {"gtin_only": "GTIN only", "title_similarity": "Title similarity", "classifier": "Classifier, no guards",
               "resolver": "Resolver"}
INK, MUTED, HI, BASE, BAD, RULE = "#1d2230", "#5d6576", "#2f5d9e", "#b4bccb", "#c2412d", "#e3e6ec"


def _esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def _svg(w: int, h: int, body: str, title: str) -> str:
    return (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w}" height="{h}" role="img" aria-label="{_esc(title)}" '
            f'font-family="Inter, Helvetica, Arial, sans-serif"><rect width="{w}" height="{h}" fill="#ffffff"/>{body}</svg>\n')


def bars(rows: list[tuple[str, float, bool]], title: str, fmt, w=720, x0=250, maxv=None, colour=HI) -> str:
    h = 46 + 30 * len(rows)
    maxv = maxv or max(v for _, v, _ in rows) * 1.12
    body = f'<text x="16" y="26" font-size="15" font-weight="600" fill="{INK}">{_esc(title)}</text>'
    for k, (label, v, hi) in enumerate(rows):
        y = 44 + 30 * k
        bw = (w - x0 - 80) * v / maxv
        body += f'<text x="{x0 - 10}" y="{y + 15}" font-size="13" text-anchor="end" fill="{INK if hi else MUTED}" font-weight="{600 if hi else 400}">{_esc(label)}</text>'
        body += f'<rect x="{x0}" y="{y + 3}" width="{max(bw, 1):.1f}" height="18" rx="3" fill="{colour if hi else BASE}"/>'
        body += f'<text x="{x0 + bw + 8:.1f}" y="{y + 16}" font-size="13" fill="{INK}">{fmt(v)}</text>'
    return _svg(w, h, body, title)


def scatter(points: list[tuple[str, float, float, bool]], title: str, w=720, h=360) -> str:
    x0, y0, x1, y1 = 70, 50, w - 40, h - 50
    xs = [p[1] for p in points]
    ys = [p[2] for p in points]
    xmax = max(xs) * 1.15 or 1
    ymin, ymax = min(ys) - 0.05, max(ys) + 0.05
    X = lambda v: x0 + (x1 - x0) * v / xmax
    Y = lambda v: y1 - (y1 - y0) * (v - ymin) / (ymax - ymin)
    body = f'<text x="16" y="26" font-size="15" font-weight="600" fill="{INK}">{_esc(title)}</text>'
    body += f'<line x1="{x0}" y1="{y1}" x2="{x1}" y2="{y1}" stroke="{RULE}"/><line x1="{x0}" y1="{y0}" x2="{x0}" y2="{y1}" stroke="{RULE}"/>'
    body += f'<text x="{(x0 + x1) / 2}" y="{h - 14}" font-size="12" text-anchor="middle" fill="{MUTED}">cost per 1,000 new listings (EUR)</text>'
    body += f'<text x="18" y="{(y0 + y1) / 2}" font-size="12" text-anchor="middle" fill="{MUTED}" transform="rotate(-90 18 {(y0 + y1) / 2})">fully findable</text>'
    for k in range(5):
        v = ymin + (ymax - ymin) * k / 4
        body += f'<text x="{x0 - 8}" y="{Y(v) + 4:.1f}" font-size="11" text-anchor="end" fill="{MUTED}">{v:.0%}</text>'
    for label, x, y, hi in points:
        body += f'<circle cx="{X(x):.1f}" cy="{Y(y):.1f}" r="{7 if hi else 5}" fill="{HI if hi else BASE}" stroke="#fff" stroke-width="2"/>'
        anchor = "end" if X(x) > x1 - 140 else "start"
        dx = -10 if anchor == "end" else 10
        body += f'<text x="{X(x) + dx:.1f}" y="{Y(y) - 8:.1f}" font-size="12" text-anchor="{anchor}" fill="{INK if hi else MUTED}">{_esc(label)}</text>'
    return _svg(w, h, body, title)


def lines(series: list[tuple[str, list[tuple[int, float]], bool]], title: str, wave: int, w=720, h=320) -> str:
    x0, y0, x1, y1 = 60, 50, w - 170, h - 50
    allx = [x for _, pts, _ in series for x, _ in pts]
    ally = [y for _, pts, _ in series for _, y in pts]
    xmin, xmax = min(allx), max(allx)
    ymin, ymax = min(ally) - 0.01, max(ally) + 0.01
    X = lambda v: x0 + (x1 - x0) * (v - xmin) / max(xmax - xmin, 1)
    Y = lambda v: y1 - (y1 - y0) * (v - ymin) / (ymax - ymin)
    body = f'<text x="16" y="26" font-size="15" font-weight="600" fill="{INK}">{_esc(title)}</text>'
    body += f'<line x1="{x0}" y1="{y1}" x2="{x1}" y2="{y1}" stroke="{RULE}"/>'
    for k in range(5):
        v = ymin + (ymax - ymin) * k / 4
        body += f'<text x="{x0 - 8}" y="{Y(v) + 4:.1f}" font-size="11" text-anchor="end" fill="{MUTED}">{v:.1%}</text>'
    for x in range(xmin, xmax + 1):
        body += f'<text x="{X(x):.1f}" y="{y1 + 18}" font-size="11" text-anchor="middle" fill="{MUTED}">week {x}</text>'
    for label, pts, hi in series:
        c = HI if hi else BASE
        d = " ".join(f"{'M' if i == 0 else 'L'}{X(x):.1f},{Y(y):.1f}" for i, (x, y) in enumerate(pts))
        body += f'<path d="{d}" fill="none" stroke="{c}" stroke-width="2.5"/>'
        for x, y in pts:
            body += f'<circle cx="{X(x):.1f}" cy="{Y(y):.1f}" r="4" fill="{c}"/>'
        lx, ly = pts[-1]
        body += f'<text x="{X(lx) + 10:.1f}" y="{Y(ly) + 4:.1f}" font-size="12" fill="{INK if hi else MUTED}">{_esc(label)}</text>'
    return _svg(w, h, body, title)


def _pct(v: float) -> str:
    return f"{100 * v:.1f}%"


def render(root: Path) -> None:
    res = root / "results"
    split = "heldout" if (res / "heldout.json").exists() else "dev"
    r = json.loads((res / f"{split}.json").read_text())
    cl = json.loads((res / f"claims-{split}.json").read_text()) if (res / f"claims-{split}.json").exists() else None
    D, M = r["designs"], r["matching"]
    charts = root / "docs/charts"
    charts.mkdir(parents=True, exist_ok=True)
    order = ["seller_rules", "small_only", "llm_all", "cascade", "resolver"]
    (charts / "findable.svg").write_text(bars([(NAMES[d], D[d]["findable_share"], d == "resolver") for d in order],
                                              "New listings fully findable: right category and every key filter value right", _pct, maxv=1.0))
    (charts / "wrong.svg").write_text(bars([(NAMES[d], D[d]["wrong_values_per_1k"], d == "resolver") for d in order],
                                           "Wrong filter values published per 1,000 new listings", lambda v: f"{v:.0f}", colour=BAD))
    (charts / "cost.svg").write_text(scatter([(NAMES[d], D[d]["cost_per_1k_eur"], D[d]["findable_share"], d in ("cascade", "resolver"))
                                              for d in order], "What each design costs and what it gets"))
    wk = r["weekly"]
    ser = []
    for d, hi in (("cascade", True), ("cascade_frozen", False)):
        pts = [(x["week"], x["category_accuracy"]) for x in wk[d] if x["cohort"] == "importer"]
        ser.append(("retrained weekly" if hi else "never retrained", pts, hi))
    (charts / "flywheel.svg").write_text(lines(ser, "Category accuracy on the bulk importers' listings", r["wave_week"]))
    (charts / "matching.svg").write_text(bars([(MATCH_NAMES[d], M[d]["attached_to_existing_page"], d == "resolver") for d in MATCH_NAMES],
                                              "New listings attached to their existing product page", _pct, maxv=1.0))

    def row(d):
        x = D[d]
        return (f"| {NAMES[d]} | {_pct(x['category_accuracy'])} | {_pct(x['facet_coverage'])} | {_pct(x['facet_precision'])} | "
                f"{x['wrong_values_per_1k']:.0f} | **{_pct(x['findable_share'])}** | €{x['cost_per_1k_eur']:.2f} | {x['review_hours_per_1k']:.2f} |")

    table = "\n".join(row(d) for d in ["seller_rules", "small_only", "llm_all", "cascade", "cascade_no_grounding",
                                         "cascade_no_reviewers", "cascade_frozen", "resolver"])
    mt = "\n".join(f"| {MATCH_NAMES[d]} | {_pct(M[d]['precision'])} | {_pct(M[d]['recall'])} | {_pct(M[d]['attached_to_existing_page'])} | "
                   f"{_pct(M[d]['attached_when_identifiable'])} | {M[d]['new_listings_in_mixed_clusters_per_1k']:.0f} | {M[d]['review_hours']:.1f} |"
                   for d in MATCH_NAMES)
    sw = "\n".join(f"| {h} | {_pct(v['findable_share'])} | {v['wrong_values_per_1k']:.0f} | €{v['cost_per_1k_eur']:.2f} |"
                   for h, v in sorted(r["sweep"].items(), key=lambda kv: float(kv[0])))
    sens = "\n".join(f"| {name.replace('_', ' ')} | {_pct(v['llm_all']['findable_share'])} | {v['llm_all']['wrong_values_per_1k']:.0f} | "
                     f"{_pct(v['cascade']['findable_share'])} | {v['cascade']['wrong_values_per_1k']:.0f} |" for name, v in r["sensitivity"].items())
    claims_md = ""
    if cl:
        claims_md = f"**{cl['held']} of {cl['total']} hold on the {split} world.**\n\n| | Claim |\n|---|---|\n" + "\n".join(
            f"| {'✅' if c['holds'] else '❌'} | {c['text']} |" for c in cl["claims"])
    C = r["compare"]
    fw = r["flywheel"]
    vals = {
        "split": "held-out" if split == "heldout" else "dev",
        "seed": r["seed"], "listings": f"{r['listings']:,}", "stream": f"{r['stream_listings']:,}", "products": f"{r['products']:,}",
        "sellers": r["sellers"], "history": f"{r['history_listings']:,}", "weeks": r["weeks"], "wave": r["wave_week"],
        "table": table, "match_table": mt, "sweep_table": sw, "sens_table": sens, "claims": claims_md,
        "f_res": _pct(D["resolver"]["findable_share"]), "f_rules": _pct(D["seller_rules"]["findable_share"]),
        "f_llm": _pct(D["llm_all"]["findable_share"]), "f_small": _pct(D["small_only"]["findable_share"]),
        "w_res": f"{D['resolver']['wrong_values_per_1k']:.0f}", "w_llm": f"{D['llm_all']['wrong_values_per_1k']:.0f}",
        "w_rules": f"{D['seller_rules']['wrong_values_per_1k']:.0f}", "w_casc": f"{D['cascade']['wrong_values_per_1k']:.0f}",
        "w_nog": f"{D['cascade_no_grounding']['wrong_values_per_1k']:.0f}",
        "c_casc": f"€{D['cascade']['cost_per_1k_eur']:.2f}", "c_llm": f"€{D['llm_all']['cost_per_1k_eur']:.2f}",
        "c_res": f"€{D['resolver']['cost_per_1k_eur']:.2f}",
        "d_rules": f"{100 * C['resolver_vs_seller_rules']['findable_diff']:+.1f}",
        "ci_rules": f"{100 * C['resolver_vs_seller_rules']['findable_ci'][0]:.1f} to {100 * C['resolver_vs_seller_rules']['findable_ci'][1]:.1f}",
        "d_llm": f"{100 * C['resolver_vs_llm_all']['findable_diff']:+.1f}",
        "ci_llm": f"{100 * C['resolver_vs_llm_all']['findable_ci'][0]:.1f} to {100 * C['resolver_vs_llm_all']['findable_ci'][1]:.1f}",
        "cat_casc": _pct(D["cascade"]["category_accuracy"]), "cat_rules": _pct(D["seller_rules"]["category_accuracy"]),
        "reader_share": _pct(D["cascade"]["reader_share"]), "vision_share": _pct(D["cascade"]["vision_share"]),
        "reviewed_share": _pct(D["cascade"]["reviewed_share"]), "missing": f"{D['cascade']['missing_per_1k']:.0f}",
        "readable": _pct(r["readable_share"]), "filled": f"{D['resolver']['facets_filled']:,}",
        "corrected": D["resolver"]["facets_corrected"],
        "att_res": _pct(M["resolver"]["attached_to_existing_page"]), "att_gtin": _pct(M["gtin_only"]["attached_to_existing_page"]),
        "mix_res": f"{M['resolver']['new_listings_in_mixed_clusters_per_1k']:.0f}", "mix_gtin": f"{M['gtin_only']['new_listings_in_mixed_clusters_per_1k']:.0f}",
        "mix_clf": f"{M['classifier']['new_listings_in_mixed_clusters_per_1k']:.0f}", "p_res": _pct(M["resolver"]["precision"]),
        "pair_hours": f"{M['resolver']['review_hours']:.1f}", "held_variant": f"{M['resolver']['held_as_variant']:,}",
        "imp_acc_r": _pct(fw["importer_last_week_accuracy"]["cascade"]), "imp_acc_f": _pct(fw["importer_last_week_accuracy"]["cascade_frozen"]),
        "imp_auto_r": _pct(fw["importer_auto_share_last_two_weeks"]["cascade"]), "imp_auto_f": _pct(fw["importer_auto_share_last_two_weeks"]["cascade_frozen"]),
        "hours_rev": f"{D['cascade']['review_hours_per_1k']:.2f}",
    }
    tpl = (root / "docs/README.template.md").read_text()
    for k, v in vals.items():
        tpl = tpl.replace("{{" + k + "}}", str(v))
    (root / "README.md").write_text(tpl)
