"""
The resolver as a service: one listing in, a decision out, with the evidence for every published value.

In production the reader is `OpenAIReader` (or a vLLM-served open model behind the same interface) and models are
loaded from the registry. Here the small models are trained on the dev world's reviewed catalogue at start-up (a few
seconds), and with no reader configured, anything the small models are unsure about comes back as `needs_reader`
rather than being guessed.
"""
from __future__ import annotations

from pathlib import Path

import yaml

from scr.resolve.models import AttributeAssigner, Categoriser, listing_text
from scr.resolve.parse import ATTR_DIM, mentions
from scr.resolve.route import key_facets
from scr.world.catalogue import build
from scr.world.taxonomy import BY_CODE, CODES


class Engine:
    def __init__(self, cfg: dict, cat: Categoriser, attrs: AttributeAssigner):
        self.cfg, self.cat, self.attrs = cfg, cat, attrs
        self.t = cfg["thresholds"]

    @classmethod
    def from_reviewed_catalogue(cls, root: Path) -> "Engine":
        w = yaml.safe_load((root / "configs/world.yml").read_text())
        cfg = yaml.safe_load((root / "configs/resolver.yml").read_text())
        world = build(w, w["seeds"]["dev"])
        hist = [lst for lst in world.listings if lst.week == 0]
        P = world.products
        cat = Categoriser(cfg["categoriser"]["C"]).fit(
            [listing_text(lst.title, lst.description, lst.seller_category) for lst in hist], [P[lst.pid].category for lst in hist])
        attrs = AttributeAssigner().fit([(P[lst.pid].category, mentions(lst.title, lst.description), P[lst.pid].attrs) for lst in hist])
        return cls(cfg, cat, attrs)

    def resolve(self, title: str, description: str = "", seller_category: str = "") -> dict:
        if seller_category and seller_category not in CODES:
            seller_category = ""
        top, conf, second = self.cat.predict([listing_text(title, description, seller_category)])
        cat, c = top[0], float(conf[0])
        ms = mentions(title, description)
        g = self.attrs.assign(cat, ms)
        facets, open_, missing = {}, [], []
        for a in key_facets(cat):
            ga = g[a]
            ev = [m.raw for m in ms if m.dim == ATTR_DIM[a]]
            if ga.value is not None and ga.conf >= self.t["attr_accept"]:
                facets[a] = {"value": ga.value, "confidence": round(ga.conf, 3), "source": "small_model", "evidence": ev,
                             "note": ga.reason if ga.reason != "ok" else None}
            elif ga.candidates > 0 or next(x for x in BY_CODE[cat].attrs if x.name == a).visual:
                open_.append({"facet": a, "best_guess": ga.value, "confidence": round(ga.conf, 3), "evidence": ev})
            else:
                missing.append(a)
        route = "publish"
        if c < self.t["category_accept"] or open_:
            route = "needs_reader"
        return {
            "category": {"code": cat, "confidence": round(c, 3), "runner_up": second[0],
                         "seller_category_agrees": (seller_category == cat) if seller_category else None},
            "facets": facets,
            "open": open_,
            "missing": missing,
            "route": route,
        }
