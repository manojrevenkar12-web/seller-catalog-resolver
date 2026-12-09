"""
The small models, trained on the reviewed catalogue (and, week by week, on what reviewers confirm):

- `Categoriser`: character n-gram TF-IDF and a multinomial logistic regression over title, description labels and
  the seller's own category pick. Cheap, multilingual by construction, retrained in seconds.
- `AttributeAssigner`: decides which parsed number is which attribute ("4x40": diameter or length? "13 mm": chuck or
  something else?). A logistic regression over hashed features of each (attribute, mention) pair.

Both report a confidence; `route.py` decides what to do with it. Validation (`snap`) is code: a value is published
only if it is one the category allows, within a tolerance, after an optional centimetre/millimetre slip fix.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from sklearn.feature_extraction import FeatureHasher
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression

from scr.resolve.parse import ATTR_DIM, Mention, mentions, norm
from scr.world.taxonomy import BY_CODE, CODES

TOL = 0.07
NUMERIC_DIMS = {"voltage", "charge", "length", "torque", "power", "mass", "thread", "count", "section", "pressure",
                "volume", "flux", "temperature", "outlets"}
ENUM_DIMS = {"colour", "material", "finish", "socket"}


def snap(cat: str, attr: str, value, allow_slip_fix: bool = True) -> tuple[object | None, str]:
    """Validate a value against the category schema. Returns (canonical value or None, reason)."""
    a = next((x for x in BY_CODE[cat].attrs if x.name == attr), None)
    if a is None or value is None:
        return None, "no_attr"
    if ATTR_DIM[attr] in ENUM_DIMS:
        return (value, "ok") if value in a.values else (None, "not_allowed")
    allowed = np.array(a.values, dtype=float)
    v = float(value)
    rel = np.abs(allowed - v) / allowed
    i = int(rel.argmin())
    if rel[i] <= TOL:
        return a.values[i], "ok"
    if allow_slip_fix and ATTR_DIM[attr] == "length":
        rel2 = np.abs(allowed - v / 10) / allowed
        j = int(rel2.argmin())
        if rel2[j] <= TOL:
            return a.values[j], "unit_slip_fixed"
    return None, "out_of_range"


def listing_text(title: str, desc: str, seller_cat: str) -> str:
    labels = " ".join(part.split(":")[0] for part in (desc or "").split(" | ") if ":" in part)
    return f"{norm(title)} || {norm(labels)} || sc_{seller_cat}"


class Categoriser:
    def __init__(self, C: float = 8.0):
        self.vec = TfidfVectorizer(analyzer="char_wb", ngram_range=(2, 5), min_df=2, sublinear_tf=True, max_features=120_000)
        self.clf = LogisticRegression(C=C, max_iter=400)

    def fit(self, texts: list[str], cats: list[str]) -> "Categoriser":
        X = self.vec.fit_transform(texts)
        self.clf.fit(X, cats)
        self.classes = list(self.clf.classes_)
        return self

    def predict(self, texts: list[str]) -> tuple[list[str], np.ndarray, list[str]]:
        P = self.clf.predict_proba(self.vec.transform(texts))
        order = np.argsort(-P, axis=1)
        top = [self.classes[i] for i in order[:, 0]]
        second = [self.classes[i] for i in order[:, 1]]
        conf = P[np.arange(len(P)), order[:, 0]]
        return top, conf, second


def _feats(cat: str, attr: str, m: Mention, n_same_dim: int, rank: int) -> list[str]:
    fit_value, reason = snap(cat, attr, m.value, allow_slip_fix=False)
    fit = "fit" if fit_value is not None else ("slip" if snap(cat, attr, m.value)[1] == "unit_slip_fixed" else "nofit")
    ctx = m.context.split() or ["_"]
    f = [f"a={attr}|bias", f"a={attr}|pat={m.pattern}", f"a={attr}|where={m.where}", f"a={attr}|fit={fit}",
         f"a={attr}|cat={cat}|pat={m.pattern}", f"a={attr}|n={min(n_same_dim, 4)}", f"a={attr}|rank={min(rank, 3)}",
         f"a={attr}|cat={cat}|fit={fit}"]
    f += [f"a={attr}|ctx={w}" for w in ctx]
    f += [f"a={attr}|cat={cat}|ctx={w}" for w in ctx]
    return f


@dataclass
class AttrGuess:
    value: object | None
    conf: float
    reason: str
    candidates: int


class AttributeAssigner:
    def __init__(self):
        self.h = FeatureHasher(n_features=2**18, input_type="string", alternate_sign=False)
        self.clf = LogisticRegression(C=2.0, max_iter=500)

    @staticmethod
    def _pairs(cat: str, ms: list[Mention]):
        for a in BY_CODE[cat].attrs:
            dim = ATTR_DIM[a.name]
            if dim not in NUMERIC_DIMS:
                continue
            cands = [m for m in ms if m.dim == dim]
            for rank, m in enumerate(cands):
                yield a.name, m, len(cands), rank

    def fit(self, rows: list[tuple[str, list[Mention], dict]]) -> "AttributeAssigner":
        X, y = [], []
        for cat, ms, truth in rows:
            for attr, m, n, rank in self._pairs(cat, ms):
                if attr not in truth:  # a reviewer left it open: no label either way
                    continue
                X.append(_feats(cat, attr, m, n, rank))
                tv = truth.get(attr)
                sv, _ = snap(cat, attr, m.value)
                y.append(int(tv is not None and sv == tv))
        self.clf.fit(self.h.transform(X), y)
        return self

    def assign(self, cat: str, ms: list[Mention]) -> dict[str, AttrGuess]:
        out: dict[str, AttrGuess] = {}
        pairs = list(self._pairs(cat, ms))
        probs = self.clf.predict_proba(self.h.transform([_feats(cat, a, m, n, r) for a, m, n, r in pairs]))[:, 1] if pairs else []
        by_attr: dict[str, dict] = {}
        for (attr, m, _, _), p in zip(pairs, probs):
            v, reason = snap(cat, attr, m.value)
            if v is None:
                continue
            d = by_attr.setdefault(attr, {})
            # several mentions of the same value support each other
            prev_p, prev_r = d.get(v, (0.0, reason))
            d[v] = (1 - (1 - prev_p) * (1 - p), prev_r if prev_r == "ok" else reason)
        for a in BY_CODE[cat].attrs:
            dim = ATTR_DIM[a.name]
            if dim in ENUM_DIMS:
                vals = {}
                for m in ms:
                    if m.dim == dim:
                        sv, _ = snap(cat, a.name, m.value)
                        if sv is not None:
                            vals[sv] = max(vals.get(sv, 0.0), 0.97 if m.pattern == "label_enum" else 0.9)
                if not vals:
                    out[a.name] = AttrGuess(None, 0.0, "absent", 0)
                elif len(vals) == 1:
                    (v, c), = vals.items()
                    out[a.name] = AttrGuess(v, c, "ok", 1)
                else:
                    best = max(vals, key=vals.get)
                    out[a.name] = AttrGuess(best, 0.35, "ambiguous", len(vals))
                continue
            d = by_attr.get(a.name)
            if not d:
                out[a.name] = AttrGuess(None, 0.0, "absent", 0)
                continue
            ranked = sorted(d.items(), key=lambda kv: -kv[1][0])
            v, (p, reason) = ranked[0]
            p2 = ranked[1][1][0] if len(ranked) > 1 else 0.0
            conf = p * (1 - 0.8 * p2)
            out[a.name] = AttrGuess(v, float(conf), reason, len(ranked))
        return out


def parse_all(listings) -> list[list[Mention]]:
    return [mentions(lst.title, lst.description) for lst in listings]


__all__ = ["Categoriser", "AttributeAssigner", "AttrGuess", "snap", "listing_text", "parse_all", "CODES"]
