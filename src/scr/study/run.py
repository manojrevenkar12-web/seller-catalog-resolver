"""
The study. One world, every design on the same listings, week by week.

1. Catalogue designs (categorise + extract): seller's own category with rules, the small models alone, the reader
   (LLM/VLM) on everything, and the cascade with its ablations. The cascade retrains its small models each week on
   what reviewers confirmed; `cascade_frozen` does not.
2. Matching designs on top of the cascade's output: GTIN only, title similarity, a classifier, and the resolver
   (classifier + facet guard + pair review), followed by cluster enrichment.
3. The end-to-end resolver: cascade + matching + enrichment.
4. Reviewer-hours sweep and reader-accuracy sensitivity.
"""
from __future__ import annotations

import time

import numpy as np

from scr.resolve.match import MATCH_DESIGNS, Embedder, PairModel, candidates, enrich, features, match, nodes_for
from scr.resolve.parse import mentions
from scr.resolve.reader import SimReader
from scr.resolve.route import DESIGNS, Resolved, Resolver, key_facets, reviewed_rows
from scr.world.catalogue import World, build
from scr.world.taxonomy import BY_CODE

CATALOGUE_DESIGNS = DESIGNS + ("cascade_frozen",)


# ------------------------------------------------------------------------------------------------- metrics


def score(world: World, res: dict[int, tuple[str, dict]], lids: list[int], cost: dict[int, float] | None = None,
          review_s: dict[int, float] | None = None) -> dict:
    P, L = world.products, world.listings
    n = len(lids)
    cat_ok = findable = total = correct = wrong = published = 0
    per = np.zeros((n, 3))  # findable, wrong values, correct values per listing (for paired bootstraps)
    for k, lid in enumerate(lids):
        truth = P[L[lid].pid]
        cat, facets = res[lid]
        ok_cat = cat == truth.category
        cat_ok += ok_cat
        keys = key_facets(truth.category)
        total += len(keys)
        c = sum(1 for a in keys if ok_cat and facets.get(a) == truth.attrs[a])
        w = sum(1 for a, v in facets.items() if not ok_cat or truth.attrs.get(a) != v)
        correct += c
        wrong += w
        published += len(facets)
        f = int(ok_cat and c == len(keys))
        findable += f
        per[k] = (f, w, c)
    out = {
        "listings": n,
        "category_accuracy": round(cat_ok / n, 4),
        "facet_coverage": round(correct / total, 4),
        "facet_precision": round(correct / max(published, 1), 4),
        "wrong_values_per_1k": round(1000 * wrong / n, 1),
        "findable_share": round(findable / n, 4),
    }
    if cost is not None:
        out["cost_per_1k_eur"] = round(1000 * sum(cost[i] for i in lids) / n, 2)
    if review_s is not None:
        out["review_hours_per_1k"] = round(1000 * sum(review_s.get(i, 0.0) for i in lids) / n / 3600, 2)
    return out, per


def paired_ci(a: np.ndarray, b: np.ndarray, seed: int, reps: int = 2000) -> list[float]:
    """95% bootstrap interval of mean(a - b) over the same listings."""
    r = np.random.default_rng(seed)
    d = a - b
    idx = r.integers(0, len(d), (reps, len(d)))
    m = d[idx].mean(axis=1)
    return [round(float(np.percentile(m, 2.5)), 4), round(float(np.percentile(m, 97.5)), 4)]


def pairwise(labels: list[int], truth: list[int], hist_mask: np.ndarray) -> dict:
    """Pairwise precision and recall of merges, leaving out pairs inside the reviewed catalogue that were never in
    question (same product, both reviewed)."""
    from collections import Counter

    cells = Counter(zip(labels, truth))
    pred = Counter(labels)
    true = Counter(truth)
    c2 = lambda x: x * (x - 1) // 2
    tp = sum(c2(v) for v in cells.values())
    fp = sum(c2(v) for v in pred.values()) - tp
    fn = sum(c2(v) for v in true.values()) - tp
    hh = Counter(t for t, h in zip(truth, hist_mask) if h)
    known = sum(c2(v) for v in hh.values())
    tp -= known
    return {"precision": round(tp / max(tp + fp, 1), 4), "recall": round(tp / max(tp + fn, 1), 4),
            "wrong_pairs": int(fp), "missed_pairs": int(fn)}


# ---------------------------------------------------------------------------------------------- the study


def run_catalogue(design: str, world: World, cfg: dict, ms: list, history_rows: list, reader: SimReader,
                  hours: float | None = None) -> list[Resolved]:
    c = dict(cfg)
    if hours is not None:
        c = {**cfg, "reviewers": {**cfg["reviewers"], "hours_per_week": hours}}
    resolver = Resolver(c, world, reader)
    resolver.train(history_rows)
    base = "cascade" if design == "cascade_frozen" else design
    rows = list(history_rows)
    out: list[Resolved] = []
    ms_by = {i: m for i, m in enumerate(ms)}
    for week in range(1, world.weeks + 1):
        batch = [lst for lst in world.listings if lst.week == week]
        res = resolver.resolve(base, batch, [ms[lst.lid] for lst in batch])
        out += res
        if design in ("cascade", "cascade_no_grounding"):
            rows += reviewed_rows(world, res, ms_by, silver=cfg["retrain"]["silver_labels"])
            resolver.train(rows)
    return out


def run_world(world_cfg: dict, cfg: dict, seed: int, sweep: bool = True) -> dict:
    t0 = time.time()
    world = build(world_cfg, seed)
    L, P = world.listings, world.products
    ms = [mentions(lst.title, lst.description) for lst in L]
    hist = [lst for lst in L if lst.week == 0]
    stream = [lst.lid for lst in L if lst.week > 0]
    history_rows = [(lst, ms[lst.lid], P[lst.pid].category, dict(P[lst.pid].attrs)) for lst in hist]
    reader = SimReader(cfg, seed)
    out: dict = {"seed": seed, "listings": len(L), "products": len(P), "stream_listings": len(stream),
                 "history_listings": len(hist), "weeks": world.weeks, "wave_week": world.wave_week,
                 "sellers": len(world.sellers), "languages": sorted({lst.lang for lst in L})}
    # How much of each listing can be read at all: every key facet written in the text or visible in the photo.
    def knowable(lst):
        cat = BY_CODE[P[lst.pid].category]
        return all(lst.in_text.get(a.name) or (a.visual and a.name in lst.image) for a in cat.attrs if a.key)
    out["readable_share"] = round(float(np.mean([knowable(L[i]) for i in stream])), 4)

    # 1. catalogue designs
    results: dict[str, list[Resolved]] = {}
    per: dict[str, np.ndarray] = {}
    out["designs"] = {}
    for d in CATALOGUE_DESIGNS:
        rs = run_catalogue(d, world, cfg, ms, history_rows, reader)
        results[d] = rs
        resmap = {r.lid: (r.category, r.attrs) for r in rs}
        m, pr = score(world, resmap, stream, {r.lid: r.cost_eur for r in rs}, {r.lid: r.review_seconds for r in rs})
        m["reader_share"] = round(float(np.mean([r.reader_called for r in rs])), 4)
        m["vision_share"] = round(float(np.mean([r.vision_called for r in rs])), 4)
        m["reviewed_share"] = round(float(np.mean([r.reviewed for r in rs])), 4)
        m["missing_per_1k"] = round(1000 * float(np.mean([r.missing for r in rs])), 1)
        out["designs"][d] = m
        per[d] = pr

    # 2. matching on the cascade's output
    emb = Embedder()([lst.title for lst in L])
    casc = {r.lid: r for r in results["cascade"]}
    published = {}
    for lst in L:
        if lst.week == 0:
            truth = P[lst.pid]
            published[lst.lid] = (truth.category, {a: truth.attrs[a] for a in key_facets(truth.category)}, True)
        else:
            r = casc[lst.lid]
            published[lst.lid] = (r.category, dict(r.attrs), False)
    nodes = nodes_for(L, published)
    init = [P[lst.pid].pid if lst.week == 0 else -1 for lst in L]
    truth_pid = [lst.pid for lst in L]
    model = _train_pairs(world, nodes, emb)
    hist_mask = np.array([lst.week == 0 for lst in L])
    rv = cfg["reviewers"]
    pair_seconds = rv["hours_per_week"] * 3600 * rv["pair_share"] * world.weeks
    out["matching"] = {}
    labels_by, corrections_by = {}, {}
    for d in MATCH_DESIGNS:
        labels, st = match(d, nodes, emb, model, init, cfg, truth_pid, seed, pair_seconds,
                           page_code={p.pid: p.code for p in P} if d == "resolver" else None)
        labels_by[d] = labels
        corrections_by[d] = st.pop("corrections", {})
        st["listings_corrected"] = len(corrections_by[d])
        pw = pairwise(labels, truth_pid, hist_mask)
        attached = _attached(world, labels, nodes)
        out["matching"][d] = {**pw, **attached, **{k: v for k, v in st.items() if k != "review_seconds"},
                              "review_hours": round(st.get("review_seconds", 0) / 3600, 1)}

    # 3. end to end: cascade + matching + enrichment
    enriched, est = enrich(nodes, labels_by["resolver"], corrections_by["resolver"])
    resmap = {lid: (published[lid][0], enriched[lid]) for lid in stream}
    pair_cost = out["matching"]["resolver"]["review_hours"] * rv["eur_per_hour"]
    cost = {r.lid: r.cost_eur + pair_cost / len(stream) for r in results["cascade"]}
    review_s = {r.lid: r.review_seconds + out["matching"]["resolver"]["review_hours"] * 3600 / len(stream) for r in results["cascade"]}
    m, pr = score(world, resmap, stream, cost, review_s)
    m.update(est)
    m["reader_share"] = out["designs"]["cascade"]["reader_share"]
    m["vision_share"] = out["designs"]["cascade"]["vision_share"]
    m["reviewed_share"] = out["designs"]["cascade"]["reviewed_share"]
    out["designs"]["resolver"] = m
    per["resolver"] = pr

    # paired comparisons on the same listings
    out["compare"] = {}
    for other in ("seller_rules", "small_only", "llm_all", "cascade"):
        out["compare"][f"resolver_vs_{other}"] = {
            "findable_diff": round(float((per["resolver"][:, 0] - per[other][:, 0]).mean()), 4),
            "findable_ci": paired_ci(per["resolver"][:, 0], per[other][:, 0], seed + 1),
            "wrong_per_1k_diff": round(float(1000 * (per["resolver"][:, 1] - per[other][:, 1]).mean()), 1),
            "wrong_per_1k_ci": [round(1000 * x, 1) for x in paired_ci(per["resolver"][:, 1], per[other][:, 1], seed + 2)],
        }
    out["compare"]["cascade_vs_llm_all"] = {
        "findable_diff": round(float((per["cascade"][:, 0] - per["llm_all"][:, 0]).mean()), 4),
        "findable_ci": paired_ci(per["cascade"][:, 0], per["llm_all"][:, 0], seed + 3),
    }

    # 4. weekly flywheel: retrained vs frozen, by seller cohort
    out["weekly"] = _weekly(world, results, stream)
    imp = {d: [r for r in out["weekly"][d] if r["cohort"] == "importer"] for d in ("cascade", "cascade_frozen")}
    last = world.weeks
    acc = {d: next(r["category_accuracy"] for r in imp[d] if r["week"] == last) for d in imp}
    auto = {d: float(np.mean([r["auto_share"] for r in imp[d] if r["week"] >= last - 1])) for d in imp}
    out["flywheel"] = {"importer_last_week_accuracy": acc, "importer_auto_share_last_two_weeks": {k: round(v, 4) for k, v in auto.items()},
                       "importer_last_week_accuracy_gain": round(acc["cascade"] - acc["cascade_frozen"], 4),
                       "importer_auto_share_gain": round(auto["cascade"] - auto["cascade_frozen"], 4)}

    # 5. reviewer hours sweep and reader sensitivity
    if sweep:
        out["sweep"] = {}
        for h in cfg["study"]["review_hours_sweep"]:
            rs = run_catalogue("cascade", world, cfg, ms, history_rows, reader, hours=h)
            m, _ = score(world, {r.lid: (r.category, r.attrs) for r in rs}, stream, {r.lid: r.cost_eur for r in rs},
                         {r.lid: r.review_seconds for r in rs})
            out["sweep"][str(h)] = m
        out["sensitivity"] = {}
        for name, delta in cfg["study"]["reader_sensitivity"].items():
            c2 = {**cfg, "reader": {**cfg["reader"], **delta}}
            r2 = SimReader(c2, seed)
            row = {}
            for d in ("llm_all", "cascade"):
                rs = run_catalogue(d, world, c2, ms, history_rows, r2)
                m, _ = score(world, {r.lid: (r.category, r.attrs) for r in rs}, stream, {r.lid: r.cost_eur for r in rs})
                row[d] = {k: m[k] for k in ("findable_share", "wrong_values_per_1k", "cost_per_1k_eur")}
            out["sensitivity"][name] = row
    out["seconds"] = round(time.time() - t0, 1)
    return out


def _train_pairs(world: World, nodes, emb) -> PairModel:
    import copy

    hist_idx = [i for i, lst in enumerate(world.listings) if lst.week == 0]
    hn = [copy.copy(nodes[i]) for i in hist_idx]
    for n in hn:
        n.fixed = False
    he = emb[hist_idx]
    pairs = sorted(candidates(hn, he))
    X = features(hn, he, pairs)
    y = np.array([world.listings[hn[i].lid].pid == world.listings[hn[j].lid].pid for i, j in pairs], dtype=int)
    return PairModel().fit(X, y)


def _attached(world: World, labels: list[int], nodes) -> dict:
    """Of new listings whose product already had a page, how many were attached to it (and only to it)? Also among
    those that carry what identifies a product: its correct GTIN, or its full model code."""
    L, P = world.listings, world.products
    ident = [n.gtin == P[L[n.lid].pid].gtin or (n.code is not None and (n.code + (n.suffix or "")) == P[L[n.lid].pid].code.lower())
             for n in nodes]
    hist_root: dict[int, set] = {}
    for i, lst in enumerate(L):
        if lst.week == 0:
            hist_root.setdefault(lst.pid, set()).add(labels[i])
    eligible = ok = wrong = id_el = id_ok = 0
    root_pids: dict[int, set] = {}
    for i, lst in enumerate(L):
        root_pids.setdefault(labels[i], set()).add(lst.pid)
    for i, lst in enumerate(L):
        if lst.week == 0:
            continue
        if lst.pid in hist_root:
            eligible += 1
            good = labels[i] in hist_root[lst.pid] and len(root_pids[labels[i]]) == 1
            ok += good
            if ident[i]:
                id_el += 1
                id_ok += good
        if len(root_pids[labels[i]]) > 1:
            wrong += 1
    n_new = sum(1 for lst in L if lst.week > 0)
    return {"attached_to_existing_page": round(ok / max(eligible, 1), 4),
            "attached_when_identifiable": round(id_ok / max(id_el, 1), 4),
            "new_listings_in_mixed_clusters_per_1k": round(1000 * wrong / n_new, 1)}


def _weekly(world: World, results: dict, stream: list[int]) -> dict:
    L, S, P = world.listings, world.sellers, world.products
    out = {}
    for d in ("cascade", "cascade_frozen"):
        rows = []
        by = {r.lid: r for r in results[d]}
        for week in range(1, world.weeks + 1):
            for cohort in ("established", "importer"):
                ids = [lid for lid in stream if L[lid].week == week and S[L[lid].sid].cohort == cohort]
                if not ids:
                    continue
                rs = [by[i] for i in ids]
                auto = np.mean([not r.reader_called and not r.reviewed for r in rs])
                ok = np.mean([r.category == P[L[r.lid].pid].category for r in rs])
                rows.append({"week": week, "cohort": cohort, "listings": len(ids), "auto_share": round(float(auto), 4),
                             "category_accuracy": round(float(ok), 4),
                             "open_after_review": round(float(np.mean([bool(r.source.get('_open')) for r in rs])), 4),
                             "cost_per_1k_eur": round(1000 * float(np.mean([r.cost_eur for r in rs])), 2)})
        out[d] = rows
    return out
