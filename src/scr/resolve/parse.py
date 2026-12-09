"""
Read numbers and units out of seller text and turn them into canonical values. This is code, not a model: "1/2 inch",
"12,7 mm", "1,2 kW", "5000 mAh", "3G2,5", "M8x40", "blanc chaud" all become one number in one unit, or nothing.

Each mention keeps where it came from (title or description), the words just before it, and its pattern, because
deciding which attribute a number belongs to is a separate, learned step (`attributes.py`).
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass

from scr.world.taxonomy import ENUM_WORDS

NUM = r"(\d+(?:[.,]\d+)?)"
_UNIT = {
    "mm": ("length", 1.0), "cm": ("length", 10.0), "m": ("length", 1000.0),
    "v": ("voltage", 1.0), "volt": ("voltage", 1.0), "volts": ("voltage", 1.0), "voltios": ("voltage", 1.0),
    "ah": ("charge", 1.0), "mah": ("charge", 0.001),
    "nm": ("torque", 1.0), "w": ("power", 1.0), "kw": ("power", 1000.0),
    "g": ("mass", 1.0), "kg": ("mass", 1000.0),
    "l": ("volume", 1000.0), "ml": ("volume", 1.0),
    "bar": ("pressure", 1.0), "bars": ("pressure", 1.0),
    "lm": ("flux", 1.0), "k": ("temperature", 1.0),
    "mm²": ("section", 1.0), "mm2": ("section", 1.0),
}
_INCH = {"1/2": 12.7, "3/8": 9.5, "5/8": 15.9, "3/4": 19.05, "1": 25.4}
COUNT_PRE = r"(?:lot de|pack of|packung|caja de|confezione da|boite de|x)"
COUNT_POST = r"(?:pieces|pcs|stueck|stuck|stk|uds|unidades|pz|pezzi)"
OUTLETS = r"(?:prises|way|fach|tomas|prese)"


@dataclass
class Mention:
    dim: str
    value: float | str
    where: str          # "title" | "desc"
    context: str        # the description label, or the two words before it in the title
    pattern: str        # unit | pair_a | pair_b | thread | count | inch | enum | cable | label_enum
    raw: str


def norm(text: str) -> str:
    t = unicodedata.normalize("NFKD", text)
    t = "".join(c for c in t if not unicodedata.combining(c) or c == "²")
    return t.lower().replace("ø", "o ").replace("Ø", "o ")


def _f(s: str) -> float:
    return float(s.replace(",", "."))


def _segments(title: str, desc: str) -> list[tuple[str, str, str]]:
    segs = [("title", "", norm(title))]
    for line in (desc or "").split(" | "):
        if ":" in line:
            label, val = line.split(":", 1)
            segs.append(("desc", norm(label).strip(), norm(val).strip()))
        elif line.strip():
            segs.append(("desc", "", norm(line)))
    return segs


_UNIT_WORDS = {"mm", "cm", "m", "v", "w", "kw", "ah", "mah", "nm", "g", "kg", "l", "ml", "bar", "lm", "k", "x", "o"}


def _ctx(text: str, start: int, label: str) -> str:
    """The description label, or the last two plain words before the number (model codes and units skipped)."""
    if label:
        return label
    words = [w for w in re.split(r"\s+", text[:start]) if re.fullmatch(r"[a-z'-]+", w) and w not in _UNIT_WORDS]
    return " ".join(words[-2:])


def _nouns() -> list[str]:
    from scr.world.taxonomy import CATEGORIES
    out = {norm(n) for c in CATEGORIES for ns in c.nouns.values() for n in ns}
    return sorted(out, key=len, reverse=True)


_NOUNS = _nouns()


def _strip_nouns(text: str) -> str:
    for n in _NOUNS:
        text = text.replace(n, " ")
    return text


def mentions(title: str, desc: str) -> list[Mention]:
    out: list[Mention] = []
    for where, label, text in _segments(title, desc):
        taken: list[tuple[int, int]] = []

        def free(a: int, b: int) -> bool:
            return all(b <= x or a >= y for x, y in taken)

        for m in re.finditer(r"\bm(\d{1,2})\s*x\s*" + NUM + r"\b", text):  # M8x40
            out.append(Mention("thread", float(m.group(1)), where, _ctx(text, m.start(), label), "thread", m.group(0)))
            out.append(Mention("length", _f(m.group(2)), where, _ctx(text, m.start(), label), "pair_b", m.group(0)))
            taken.append(m.span())
        for m in re.finditer(r"\bm(\d{1,2})\b", text):
            if free(*m.span()):
                out.append(Mention("thread", float(m.group(1)), where, _ctx(text, m.start(), label), "thread", m.group(0)))
                taken.append(m.span())
        for m in re.finditer(r"(?<![\w-])" + NUM + r"\s*x\s*" + NUM + r"\s*(mm|cm)?\b", text):  # 4x40 mm, 30x60 cm
            if not free(*m.span()):
                continue
            k = 10.0 if m.group(3) == "cm" else 1.0
            c = _ctx(text, m.start(), label)
            out.append(Mention("length", _f(m.group(1)) * k, where, c, "pair_a", m.group(0)))
            out.append(Mention("length", _f(m.group(2)) * k, where, c, "pair_b", m.group(0)))
            taken.append(m.span())
        for m in re.finditer(r"\b3g" + NUM + r"\b", text):  # cable 3G2,5
            if free(*m.span()):
                out.append(Mention("section", _f(m.group(1)), where, _ctx(text, m.start(), label), "cable", m.group(0)))
                taken.append(m.span())
        for m in re.finditer(r"(?<![\d/])(\d/\d|1)\s*(?:\"|''|pouces?|inch|zoll)", text):
            if free(*m.span()) and m.group(1) in _INCH:
                out.append(Mention("length", _INCH[m.group(1)], where, _ctx(text, m.start(), label), "inch", m.group(0)))
                taken.append(m.span())
        for m in re.finditer(r"(?<![\w-])" + COUNT_PRE + r"\s*(\d+)\b", text):
            if free(*m.span()):
                out.append(Mention("count", float(m.group(1)), where, _ctx(text, m.start(), label), "count", m.group(0)))
                taken.append(m.span())
        for m in re.finditer(r"\b(\d+)\s*" + COUNT_POST + r"\b", text):
            if free(*m.span()):
                out.append(Mention("count", float(m.group(1)), where, _ctx(text, m.start(), label), "count", m.group(0)))
                taken.append(m.span())
        for m in re.finditer(r"\b(\d)\s*-?\s*" + OUTLETS + r"\b", text):
            if free(*m.span()):
                out.append(Mention("outlets", float(m.group(1)), where, _ctx(text, m.start(), label), "count", m.group(0)))
                taken.append(m.span())
        for m in re.finditer(r"\b(e27|e14|gu10)\b", text):
            out.append(Mention("socket", m.group(1).upper(), where, _ctx(text, m.start(), label), "enum", m.group(0)))
            taken.append(m.span())
        for m in re.finditer(NUM + r"\s*(mm²|mm2|mah|kw|ah|nm|mm|cm|kg|ml|lm|bars|bar|volts|voltios|volt|v|w|g|l|m|k)(?![a-z0-9/²])", text):
            if not free(*m.span()):
                continue
            dim, k = _UNIT[m.group(2)]
            v = _f(m.group(1)) * k
            pat = "unit"
            before = text[:m.start()].rstrip()
            if before == "o" or before.endswith(" o"):
                pat = "diameter_mark"
            out.append(Mention(dim, round(v, 4), where, _ctx(text, m.start(), label), pat, m.group(0)))
            taken.append(m.span())
        for m in re.finditer(r"\bo\s*" + NUM + r"\b(?!\s*(?:mm|cm))", text):  # Ø50 without unit
            if free(*m.span()):
                out.append(Mention("length", _f(m.group(1)), where, _ctx(text, m.start(), label), "diameter_mark", m.group(0)))
                taken.append(m.span())
        etext = _strip_nouns(text)
        for kind in ("colour", "material", "finish"):
            for code, words in ENUM_WORDS[kind].items():
                for ws in words.values():
                    for w in ws:
                        wn = norm(w)
                        for _ in re.finditer(r"(?<![a-z])" + re.escape(wn) + r"(?![a-z])", etext):
                            out.append(Mention(kind, code, where, label, "label_enum" if label else "enum", wn))
        for code, words in ENUM_WORDS["temperature"].items():
            for ws in words.values():
                for w in ws:
                    if norm(w) in etext:
                        out.append(Mention("temperature", float(code), where, label, "enum", norm(w)))
    return _dedupe(out)


def _dedupe(ms: list[Mention]) -> list[Mention]:
    seen, out = set(), []
    for m in ms:
        k = (m.dim, m.value, m.where, m.pattern, m.context)
        if k not in seen:
            seen.add(k)
            out.append(m)
    # "stainless steel" also matches "steel": keep the longer material word
    mats = [m for m in out if m.dim == "material"]
    if any(m.value == "stainless" for m in mats):
        out = [m for m in out if not (m.dim == "material" and m.value == "steel" and m.raw == "steel")]
    return out


ATTR_DIM = {
    "voltage_v": "voltage", "battery_ah": "charge", "chuck_mm": "length", "torque_nm": "torque", "power_w": "power",
    "disc_mm": "length", "blade_mm": "length", "weight_g": "mass", "length_mm": "length", "diameter_mm": "length",
    "thread_m": "thread", "pieces": "count", "section_mm2": "section", "cut_width_mm": "length", "pressure_bar": "pressure",
    "volume_ml": "volume", "lumen": "flux", "colour_temp_k": "temperature", "socket": "socket", "sockets": "outlets",
    "width_mm": "length", "height_mm": "length", "colour": "colour", "material": "material", "finish": "finish",
}
