"""
Who decides each field of a listing, and on what evidence.

The cascade: the small models answer first. Where they are unsure, the reader (LLM, and VLM for facts that are only in
the photo) is asked. A reader value is published only if it is grounded: some number in the text means that value,
the value is spelled out in the description, or it came from the photo. Disagreements and anything still open go to
reviewers, most valuable first, until the week's review hours run out. What is still open after that is left empty:
an empty filter value hides a listing from one filter; a wrong one shows it to the wrong customers.

The other designs exist to be compared against the cascade on the same listings: the seller's own category with
first-match rules, the small model accepted as is, and the reader on everything.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from scr.lib.keyed import tag, uniform
from scr.resolve.models import AttributeAssigner, Categoriser, listing_text, snap
from scr.resolve.parse import ATTR_DIM, Mention, norm
from scr.resolve.reader import Reading, SimReader
from scr.world.catalogue import Listing, World, spelled
from scr.world.taxonomy import BY_CODE

DESIGNS = ("seller_rules", "small_only", "llm_all", "cascade", "cascade_no_grounding", "cascade_no_reviewers")


@dataclass
class Resolved:
    lid: int
    category: str
    attrs: dict                    # key facet -> published value (absent = left empty)
    source: dict = field(default_factory=dict)  # field -> small | reader | photo | reviewer | rule | seller
    reader_called: bool = False
    vision_called: bool = False
    reviewed: bool = False
    open_fields: int = 0
    missing: int = 0               # key facets with no evidence anywhere in the listing: a request to the seller
    cost_eur: float = 0.0
    review_seconds: float = 0.0
    cat_conf: float = 1.0


def key_facets(cat: str) -> list[str]:
    return [a.name for a in BY_CODE[cat].attrs if a.key]


def grounded(cat: str, attr: str, value, ms: list[Mention], lst: Listing, vision: bool) -> str | None:
    """Is a reader value supported by the listing? Returns the kind of evidence, or None."""
    if value is None:
        return None
    dim = ATTR_DIM[attr]
    for m in ms:
        if m.dim == dim and snap(cat, attr, m.value)[0] == value:
            return "text"
    sp = spelled(attr, value, lst.lang)
    if sp and norm(sp) in norm(lst.description):
        return "words"
    a = next(x for x in BY_CODE[cat].attrs if x.name == attr)
    if vision and a.visual and lst.image:
        return "photo"
    return None


def _rules(cat: str, ms: list[Mention]) -> dict:
    out = {}
    for attr in key_facets(cat):
        for m in ms:
            if m.dim == ATTR_DIM[attr]:
                v, _ = snap(cat, attr, m.value)
                if v is not None:
                    out[attr] = v
                    break
    return out


class Resolver:
    """Holds the trained small models and resolves batches of listings under one design."""

    def __init__(self, cfg: dict, world: World, reader: SimReader):
        self.cfg, self.world, self.reader = cfg, world, reader
        self.t = cfg["thresholds"]
        self.cat_model: Categoriser | None = None
        self.attr_model: AttributeAssigner | None = None

    def train(self, rows: list[tuple[Listing, list[Mention], str, dict]]) -> None:
        texts = [listing_text(lst.title, lst.description, lst.seller_category) for lst, _, _, _ in rows]
        self.cat_model = Categoriser(self.cfg["categoriser"]["C"]).fit(texts, [c for _, _, c, _ in rows])
        self.attr_model = AttributeAssigner().fit([(c, ms, facts) for _, ms, c, facts in rows])

    # --------------------------------------------------------------------------------------------- one batch

    def resolve(self, design: str, batch: list[Listing], ms_all: list[list[Mention]]) -> list[Resolved]:
        W = self.world
        texts = [listing_text(lst.title, lst.description, lst.seller_category) for lst in batch]
        top, conf, second = self.cat_model.predict(texts)
        out: list[Resolved] = []
        base = self.cfg["small_model_cost_eur"]
        for i, lst in enumerate(batch):
            ms = ms_all[i]
            truth = W.products[lst.pid]
            importer = W.sellers[lst.sid].cohort == "importer"
            if design == "seller_rules":
                cat = lst.seller_category
                attrs = _rules(cat, ms)
                out.append(Resolved(lst.lid, cat, attrs, {a: "rule" for a in attrs}, cost_eur=0.0))
                continue
            if design == "small_only":
                cat = top[i]
                g = self.attr_model.assign(cat, ms)
                attrs = {a: g[a].value for a in key_facets(cat) if g[a].value is not None}
                out.append(Resolved(lst.lid, cat, attrs, {a: "small" for a in attrs}, cost_eur=base, cat_conf=float(conf[i])))
                continue
            if design == "llm_all":
                rd = self.reader.read(lst, truth, ms, vision=True, importer=importer)
                cat = rd.category
                attrs = {}
                for a in key_facets(cat):
                    v = snap(cat, a, rd.attrs.get(a))[0] if rd.attrs.get(a) is not None else None
                    if v is not None:
                        attrs[a] = v
                out.append(Resolved(lst.lid, cat, attrs, {a: "reader" for a in attrs}, True, rd.used_vision, cost_eur=rd.cost_eur))
                continue
            out.append(self._cascade(design, lst, ms, truth, importer, top[i], float(conf[i]), second[i]))
        if design in ("cascade", "cascade_no_grounding"):
            self._review(out, {lst.lid: (lst, m) for lst, m in zip(batch, ms_all)})
        return out

    def _cascade(self, design, lst, ms, truth, importer, top, conf, second) -> Resolved:
        t = self.t
        r = Resolved(lst.lid, top, {}, cat_conf=conf, cost_eur=self.cfg["small_model_cost_eur"])
        g = self.attr_model.assign(top, ms)
        keys = key_facets(top)
        unsure_cat = conf < t["category_accept"]
        unsure_attr = [a for a in keys if g[a].value is None or g[a].conf < t["attr_accept"]]
        rd: Reading | None = None
        if unsure_cat or unsure_attr:
            need_vision = any(next(x for x in BY_CODE[top].attrs if x.name == a).visual for a in unsure_attr) and bool(lst.image)
            rd = self.reader.read(lst, truth, ms, vision=need_vision, importer=importer)
            r.reader_called, r.vision_called = True, rd.used_vision
            r.cost_eur += rd.cost_eur
        open_cat = False
        if rd is not None and rd.category == top:
            r.source["_agreed"] = True
        if unsure_cat:
            if rd.category == top:
                pass
            elif rd.category == second:
                r.category = second
                g = self.attr_model.assign(second, ms)
                keys = key_facets(second)
            else:
                open_cat = True
        cat = r.category
        open_fields: list[str] = []
        for a in keys:
            ga = g[a]
            if ga.value is not None and ga.conf >= t["attr_accept"]:
                r.attrs[a], r.source[a] = ga.value, "small"
                continue
            rv = rd.attrs.get(a) if rd is not None else None
            rv = snap(cat, a, rv)[0] if rv is not None else None
            ev = grounded(cat, a, rv, ms, lst, rd.used_vision if rd else False) if rv is not None else None
            if design == "cascade_no_grounding" and rv is not None:
                ev = ev or "trusted"
            if rv is not None and ev is not None:
                if ga.value is None or ga.value == rv or ga.conf < t["reader_overrides_below"]:
                    r.attrs[a], r.source[a] = rv, ("photo" if ev == "photo" else "reader")
                    continue
            attr = next(x for x in BY_CODE[cat].attrs if x.name == a)
            evidence = ga.candidates > 0 or (attr.visual and bool(lst.image))
            if evidence:
                open_fields.append(a)  # something is there, the models disagree or are unsure: a person decides
            else:
                r.missing += 1         # nothing to read: ask the seller, or fill it from a matched product
        r.open_fields = len(open_fields) + (2 if open_cat else 0)
        r.source["_open"] = open_fields + (["_category"] if open_cat else [])
        return r

    # ---------------------------------------------------------------------------------------------- reviewers

    def _review(self, out: list[Resolved], by_lid: dict) -> None:
        rv = self.cfg["reviewers"]
        budget = rv["hours_per_week"] * 3600 * (1 - rv["pair_share"])
        W = self.world
        queue = sorted((x for x in out if x.open_fields), key=lambda x: (-x.open_fields, x.cat_conf, x.lid))
        for x in queue:
            opens = x.source.get("_open", [])
            secs = rv["seconds_per_listing"] + rv["seconds_per_open_field"] * len([o for o in opens if o != "_category"])
            if budget < secs:
                break
            budget -= secs
            lst, ms = by_lid[x.lid]
            truth = W.products[lst.pid]
            x.reviewed = True
            x.review_seconds = secs
            x.cost_eur += secs / 3600 * rv["eur_per_hour"]
            u = lambda *k: float(uniform(tag(W.seed, "reviewer", *k), __import__("numpy").array([x.lid]))[0])
            if "_category" in opens:
                x.category = truth.category if u("cat") < rv["accuracy"] else x.category
                x.attrs, x.source = {}, {}
                opens = key_facets(x.category)
            for a in opens:
                if a == "_category" or a not in truth.attrs:
                    continue
                cat_a = next((z for z in BY_CODE[x.category].attrs if z.name == a), None)
                if cat_a is None:
                    continue
                if a in lst.written_wrong:
                    val = lst.written_wrong[a]
                elif lst.in_text.get(a) or (cat_a.visual and a in lst.image):
                    val = truth.attrs[a]
                else:
                    continue  # nobody can read what is not there
                if u("attr", a) >= rv["accuracy"]:
                    others = [v for v in cat_a.values if v != val]
                    val = others[0] if others else val
                x.attrs[a], x.source[a] = val, "reviewer"
            x.source["_open"] = []


def reviewed_rows(world: World, res: list[Resolved], ms_by_lid: dict, silver: bool = True) -> list:
    """Training rows for next week's small models: what reviewers confirmed, and (silver) listings where the small
    model and the reader independently agreed on the category and every published facet is grounded in the text."""
    rows = []
    for x in res:
        lst = world.listings[x.lid]
        if x.reviewed:
            rows.append((lst, ms_by_lid[x.lid], x.category, dict(x.attrs)))
        elif silver and x.reader_called and x.source.get("_agreed") and not x.source.get("_open"):
            facts = {a: v for a, v in x.attrs.items() if x.source.get(a) in ("small", "reader")}
            rows.append((lst, ms_by_lid[x.lid], x.category, facts))
    return rows
