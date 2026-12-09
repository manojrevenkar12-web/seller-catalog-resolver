"""
Is this listing the same product as one already on the site? Thousands of sellers list the same drill; merged, they
share one product page, one set of reviews, one set of filter values and a price comparison. Merged wrongly, a customer
who ordered the 4.0 Ah kit receives the 2.0 Ah one.

Candidates come from three blocks: the same valid GTIN, the same model code, and the nearest neighbours by a 128-
dimension text embedding within the published category (the query `store/pgvector.py` runs against pgvector in
production; numpy does the same here). A gradient-boosted classifier scores each pair on text similarity, GTIN, brand,
model code and the published facets. The guard is code: two listings, or two clusters, whose published key facets
disagree are never merged, whatever the score. Pairs in the uncertain band go to reviewers while pair-review time lasts.
"""
from __future__ import annotations

import re
from dataclasses import dataclass

import numpy as np
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.feature_extraction.text import HashingVectorizer
from sklearn.random_projection import SparseRandomProjection

from scr.lib.keyed import tag, uniform
from scr.resolve.parse import norm
from scr.world.catalogue import gtin_valid
from scr.world.taxonomy import BRANDS, BY_CODE

DIM = 128
CODE_RE = re.compile(r"\b([a-z]{2}-\d{2}[a-z]\d)(-k\d)?\b")
BRAND_SET = {b.lower() for bs in BRANDS.values() for b in bs}
MATCH_DESIGNS = ("gtin_only", "title_similarity", "classifier", "resolver")


class Embedder:
    """Hashed character n-grams projected to 128 dimensions. Deterministic, no training, fits pgvector."""

    def __init__(self):
        self.h = HashingVectorizer(analyzer="char_wb", ngram_range=(3, 5), n_features=2**18, alternate_sign=False, norm="l2")
        self.p = SparseRandomProjection(n_components=DIM, random_state=7, dense_output=True)
        self.p.fit(self.h.transform(["warm up"]))

    def __call__(self, texts: list[str]) -> np.ndarray:
        X = self.p.transform(self.h.transform([norm(t) for t in texts]))
        X /= np.linalg.norm(X, axis=1, keepdims=True) + 1e-9
        return X.astype(np.float32)


def _brand(title: str) -> str | None:
    for w in norm(title).split():
        if w in BRAND_SET:
            return w
    return None


def _code(title: str) -> tuple[str | None, str | None]:
    m = CODE_RE.search(norm(title))
    return (m.group(1), m.group(2)) if m else (None, None)


@dataclass
class Node:
    lid: int
    category: str
    facets: dict
    gtin: str | None
    brand: str | None
    code: str | None
    suffix: str | None
    seller: int
    fixed: bool  # reviewed catalogue: its cluster is known


def nodes_for(listings, published: dict) -> list[Node]:
    out = []
    for lst in listings:
        cat, facets, fixed = published[lst.lid]
        code, suf = _code(lst.title)
        out.append(Node(lst.lid, cat, facets, lst.gtin if gtin_valid(lst.gtin) else None, _brand(lst.title), code, suf, lst.sid, fixed))
    return out


def candidates(nodes: list[Node], emb: np.ndarray, k: int = 8) -> set[tuple[int, int]]:
    pairs: set[tuple[int, int]] = set()
    by_cat: dict[str, list[int]] = {}
    for i, n in enumerate(nodes):
        by_cat.setdefault(n.category, []).append(i)
    for idx in by_cat.values():
        idx = np.array(idx)
        E = emb[idx]
        S = E @ E.T
        np.fill_diagonal(S, -1)
        kk = min(k, len(idx) - 1)
        if kk <= 0:
            continue
        nn = np.argpartition(-S, kk, axis=1)[:, :kk]
        for a, row in enumerate(nn):
            for b in row:
                i, j = int(idx[a]), int(idx[b])
                if nodes[i].fixed and nodes[j].fixed:
                    continue
                pairs.add((min(i, j), max(i, j)))
    for key in ("gtin", "code"):
        block: dict[str, list[int]] = {}
        for i, n in enumerate(nodes):
            v = getattr(n, key)
            if v:
                block.setdefault(v, []).append(i)
        for ids in block.values():
            if len(ids) > 40:
                continue
            for a in range(len(ids)):
                for b in range(a + 1, len(ids)):
                    i, j = ids[a], ids[b]
                    if not (nodes[i].fixed and nodes[j].fixed):
                        pairs.add((i, j))
    return pairs


def conflict(fa: dict, fb: dict) -> int:
    return sum(1 for a, v in fa.items() if a in fb and fb[a] != v)


def variants_of_base(nodes: list[Node]) -> dict[str, int]:
    seen: dict[str, set] = {}
    for n in nodes:
        if n.code:
            seen.setdefault(n.code, set()).add(n.suffix or "")
    return {k: len(v) for k, v in seen.items()}


def features(nodes: list[Node], emb: np.ndarray, pairs: list[tuple[int, int]]) -> np.ndarray:
    nv = variants_of_base(nodes)
    X = np.zeros((len(pairs), 14), dtype=np.float32)
    for r, (i, j) in enumerate(pairs):
        a, b = nodes[i], nodes[j]
        agree = sum(1 for k, v in a.facets.items() if b.facets.get(k) == v)
        X[r] = (
            float(emb[i] @ emb[j]),
            float(a.gtin is not None and a.gtin == b.gtin),
            float(a.gtin is not None and b.gtin is not None and a.gtin != b.gtin),
            float(a.brand is not None and a.brand == b.brand),
            float(a.brand is not None and b.brand is not None and a.brand != b.brand),
            float(a.code is not None and a.code == b.code and a.suffix == b.suffix),
            float(a.code is not None and a.code == b.code),
            float(a.code is not None and a.code == b.code and (a.suffix or "") != (b.suffix or "") and a.suffix is not None and b.suffix is not None),
            float(agree),
            float(conflict(a.facets, b.facets)),
            float(a.seller == b.seller),
            float(a.category == b.category),
            float(max(nv.get(a.code or "", 0), nv.get(b.code or "", 0))),
            float((a.code is not None and a.suffix is None) or (b.code is not None and b.suffix is None)),
        )
    return X


class PairModel:
    def __init__(self):
        self.clf = HistGradientBoostingClassifier(max_iter=200, learning_rate=0.08, random_state=3)

    def fit(self, X: np.ndarray, y: np.ndarray) -> "PairModel":
        self.clf.fit(X, y)
        return self

    def predict(self, X: np.ndarray) -> np.ndarray:
        return self.clf.predict_proba(X)[:, 1] if len(X) else np.zeros(0)


class Clusters:
    def __init__(self, nodes: list[Node], init: list[int]):
        self.parent = list(range(len(nodes)))
        self.facets: dict[int, dict[str, dict]] = {}
        root_of: dict[int, int] = {}
        for i, g in enumerate(init):
            if g >= 0:
                if g in root_of:
                    self.parent[i] = root_of[g]
                else:
                    root_of[g] = i
        for i, n in enumerate(nodes):
            r = self.find(i)
            d = self.facets.setdefault(r, {})
            for a, v in n.facets.items():
                d.setdefault(a, {}).setdefault(v, 0)
                d[a][v] += 1

    def find(self, i: int) -> int:
        while self.parent[i] != i:
            self.parent[i] = self.parent[self.parent[i]]
            i = self.parent[i]
        return i

    def majority(self, r: int) -> dict:
        return {a: max(vs, key=vs.get) for a, vs in self.facets.get(r, {}).items()}

    def would_conflict(self, i: int, j: int) -> bool:
        return conflict(self.majority(self.find(i)), self.majority(self.find(j))) > 0

    def union(self, i: int, j: int) -> None:
        a, b = self.find(i), self.find(j)
        if a == b:
            return
        self.parent[b] = a
        da, db = self.facets.setdefault(a, {}), self.facets.pop(b, {})
        for at, vs in db.items():
            for v, c in vs.items():
                da.setdefault(at, {}).setdefault(v, 0)
                da[at][v] += c

    def labels(self) -> list[int]:
        return [self.find(i) for i in range(len(self.parent))]


class Pages:
    """What the reviewed catalogue knows about each existing product page: its model code. Pages that share a base
    code are variants of one family (the 2.0 Ah and 4.0 Ah kits)."""

    def __init__(self, nodes: list[Node], init: list[int], page_code: dict[int, str]):
        self.code_of_root: dict[int, str] = {}
        self.init = init
        self.page_code = page_code

    def bind(self, C: "Clusters", nodes: list[Node]) -> None:
        self.C = C
        self.roots_by_base: dict[str, set] = {}
        for i, g in enumerate(self.init):
            if g >= 0 and g in self.page_code:
                r = C.find(i)
                code = self.page_code[g].lower()
                self.code_of_root[r] = code
                self.roots_by_base.setdefault(code.split("-k")[0], set()).add(r)

    def ambiguous(self, i: int, j: int, nodes: list[Node]) -> bool:
        """Would merging new listing i into page cluster j be a guess between variants?"""
        C = self.C
        ri, rj = C.find(i), C.find(j)
        page = rj if rj in self.code_of_root else (ri if ri in self.code_of_root else None)
        if page is None:
            return False
        new = i if page == rj else j
        code = self.code_of_root[page]
        sibs = [r for r in self.roots_by_base.get(code.split("-k")[0], ()) if r != page and C.find(r) == r]
        if not sibs:
            return False
        n = nodes[new]
        if n.code and (n.code + (n.suffix or "")) == code:
            return False
        mine = n.facets
        tgt = C.majority(page)
        if conflict(mine, tgt):
            return True
        # distinguishable only if the listing's facets rule out every sibling page
        return not all(conflict(mine, C.majority(s)) > 0 for s in sibs)


NUMERIC_KEYS = {c.code: [a.name for a in c.attrs if a.key and a.dim not in ("colour", "material", "finish")] for c in BY_CODE.values()}


def settled(C: "Clusters", i: int, j: int, nodes: list[Node]) -> bool:
    """Two new listings may merge without a person only if they are in one category and agree on every numeric key
    facet, all of them present: that is what tells variants apart."""
    a, b = nodes[i], nodes[j]
    if a.category != b.category:
        return False
    ma, mb = C.majority(C.find(i)), C.majority(C.find(j))
    keys = NUMERIC_KEYS[a.category]
    return all(k in ma and k in mb and ma[k] == mb[k] for k in keys)


def match(design: str, nodes: list[Node], emb: np.ndarray, model: PairModel | None, init: list[int], cfg: dict,
          truth_pid: list[int], seed: int, review_seconds: float, page_code: dict[int, str] | None = None) -> tuple[list[int], dict]:
    """Cluster listings. `init` holds the reviewed catalogue's product ids (-1 for new listings).
    Returns cluster labels and stats; stats["corrections"] maps a listing to facet values a reviewer corrected when
    a likely duplicate disagreed with its product page."""
    t = cfg["thresholds"]
    C = Clusters(nodes, init)
    pages = Pages(nodes, init, page_code or {})
    pages.bind(C, nodes)
    pairs = sorted(candidates(nodes, emb))
    stats = {"candidate_pairs": len(pairs), "pairs_reviewed": 0, "blocked_by_guard": 0, "held_as_variant": 0,
             "corrections": {}}
    if design == "gtin_only":
        for i, j in pairs:
            if nodes[i].gtin and nodes[i].gtin == nodes[j].gtin:
                C.union(i, j)
        return C.labels(), stats
    if design == "title_similarity":
        for i, j in pairs:
            if nodes[i].category == nodes[j].category and float(emb[i] @ emb[j]) >= 0.92:
                C.union(i, j)
        return C.labels(), stats
    X = features(nodes, emb, pairs)
    p = model.predict(X)
    order = np.argsort(-p)
    rv = cfg["reviewers"]
    budget = review_seconds
    for o in order:
        i, j = pairs[o]
        if C.find(i) == C.find(j):
            continue
        if design == "classifier":
            if p[o] >= t["match_merge"]:
                C.union(i, j)
            continue
        guard = C.would_conflict(i, j) or nodes[i].category != nodes[j].category
        has_page = C.find(i) in pages.code_of_root or C.find(j) in pages.code_of_root
        variant = pages.ambiguous(i, j, nodes) if has_page else not settled(C, i, j, nodes)
        if p[o] >= t["match_merge"] and not guard and not variant:
            C.union(i, j)
            continue
        if p[o] >= t["match_merge"] and variant and not guard:
            stats["held_as_variant"] += 1
        if p[o] >= t["match_merge"]:
            stats["blocked_by_guard"] += 1
        if p[o] >= t["match_reject"] and budget >= rv["seconds_per_pair"]:
            budget -= rv["seconds_per_pair"]
            stats["pairs_reviewed"] += 1
            same = truth_pid[nodes[i].lid] == truth_pid[nodes[j].lid]
            if float(uniform(tag(seed, "pair_review"), np.array([nodes[i].lid * 100003 + nodes[j].lid]))[0]) >= rv["accuracy"]:
                same = not same
            if same:
                if guard:  # same product, so the seller's facet is wrong: take the product page's value
                    keep, fix = (j, i) if nodes[j].fixed or not nodes[i].fixed else (i, j)
                    maj = C.majority(C.find(keep))
                    stats["corrections"][nodes[fix].lid] = {a: v for a, v in maj.items() if nodes[fix].facets.get(a, v) != v}
                C.union(i, j)
    stats["review_seconds"] = review_seconds - budget
    return C.labels(), stats


def enrich(nodes: list[Node], labels: list[int], corrections: dict | None = None) -> tuple[dict[int, dict], dict]:
    """Fill and correct facets from the matched product page. A missing facet is filled only from reviewed-catalogue
    members of the cluster, and only if all of them and every other member that has the facet agree. A value is
    replaced only where a reviewer confirmed the duplicate and saw the disagreement."""
    corrections = corrections or {}
    by: dict[int, list[int]] = {}
    for i, lab in enumerate(labels):
        by.setdefault(lab, []).append(i)
    out: dict[int, dict] = {}
    filled = fixed = 0
    for members in by.values():
        anchored = [i for i in members if nodes[i].fixed]
        for i in members:
            n = nodes[i]
            f = dict(n.facets)
            for a, v in corrections.get(n.lid, {}).items():
                f[a] = v
                fixed += 1
            if anchored and not n.fixed:
                for a in (x.name for x in BY_CODE[n.category].attrs if x.key):
                    if a in f:
                        continue
                    vals = {nodes[m].facets[a] for m in members if a in nodes[m].facets}
                    if len(vals) == 1 and all(a in nodes[m].facets for m in anchored):
                        f[a] = next(iter(vals))
                        filled += 1
            out[n.lid] = f
    return out, {"facets_filled": filled, "facets_corrected": fixed}
