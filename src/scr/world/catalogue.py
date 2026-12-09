"""
The simulated marketplace: products with a known truth, sellers with their own habits, and the listings sellers write.

A product is a real thing (one GTIN, one set of attribute values). A family holds variants that differ in a key facet:
the 2.0 Ah and the 4.0 Ah kit of the same drill, 4x40 and 4x50 screws. Sellers list products in their language and
style: units, decimal commas, pack words, model codes with or without the kit suffix, a category they picked
themselves, sometimes a GTIN and sometimes the GTIN of a sibling variant. Some facts are only in the photo.

Week 0 is the reviewed catalogue the resolver learns from. Weeks 1..N are new listings arriving. In week
`wave_week` a cohort of bulk importers joins with a style the reviewed catalogue has never seen.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from scr.lib.keyed import rng
from scr.world.taxonomy import (
    BRANDS,
    BY_CODE,
    CATEGORIES,
    COUNT_WORDS,
    ENUM_WORDS,
    FILLER,
    KIT_WORDS,
    LABELS,
    LANGS,
    NUMBER_WORDS,
    OUTLET_WORDS,
    UNIT_WORDS,
    Category,
)


@dataclass
class Product:
    pid: int
    category: str
    family: int
    brand: str
    code: str          # full model code, e.g. VX-18D2-K4
    base_code: str     # family code, e.g. VX-18D2
    gtin: str
    attrs: dict        # canonical truth
    week: int          # week the product first appears


@dataclass
class Seller:
    sid: int
    lang: str
    style: str         # compact | spaced | words | imperial | importer
    desc_rate: float   # chance a listing has a structured description
    title_attrs: float # chance a key attribute is written in the title
    code_rate: float   # chance the model code is in the title
    full_code: float   # chance the code includes the variant suffix
    gtin_rate: float
    gtin_wrong: float  # chance the GTIN is a sibling variant's
    cat_wrong: float   # chance the seller picks a confusable category
    unit_slip: float   # chance of writing cm where mm was meant
    caps: bool
    week: int          # week the seller joins (0 = established)
    cohort: str        # established | importer
    wordy: float = 0.0 # chance a described value is spelled out in words
    value_err: float = 0.0  # chance the seller writes a wrong value for a key facet


@dataclass
class Listing:
    lid: int
    sid: int
    pid: int
    week: int
    title: str
    description: str
    seller_category: str
    gtin: str | None
    image: dict        # attributes visible in the photo (truth), empty if no usable photo
    lang: str
    in_text: dict = field(default_factory=dict)   # attr -> True if the true value is written somewhere
    written_wrong: dict = field(default_factory=dict)  # attr -> the wrong value the seller wrote


@dataclass
class World:
    seed: int
    products: list[Product]
    sellers: list[Seller]
    listings: list[Listing]
    weeks: int
    wave_week: int

    def truth(self, lid: int) -> Product:
        return self.products[self.listings[lid].pid]


# --------------------------------------------------------------------------------------------------------- GTIN


def gtin13(r: np.random.Generator) -> str:
    body = [int(x) for x in r.integers(0, 10, 12)]
    body[0] = 3  # GS1 France-ish prefix
    s = sum(d * (3 if i % 2 else 1) for i, d in enumerate(body))
    return "".join(map(str, body)) + str((10 - s % 10) % 10)


def gtin_valid(g: str | None) -> bool:
    if not g or len(g) != 13 or not g.isdigit():
        return False
    d = [int(x) for x in g]
    return (sum(x * (3 if i % 2 else 1) for i, x in enumerate(d[:12])) + d[12]) % 10 == 0


# ------------------------------------------------------------------------------------------------- formatting


def _num(v: float, lang: str) -> str:
    s = f"{v:g}" if v != int(v) else str(int(v))
    return s.replace(".", ",") if lang != "en" else s


def _frac(mm: float) -> str | None:
    table = {13: '1/2"', 10: '3/8"', 15: '5/8"', 19: '3/4"'}
    return table.get(int(round(mm)))


def render_value(cat: str, attr: str, v, lang: str, style: str, r: np.random.Generator, slip: bool = False) -> str:
    """How this seller writes this value. Returns text that a parser must turn back into the canonical value."""
    imperial = style in ("imperial", "importer")
    spaced = style in ("spaced", "words")
    sp = " " if spaced else ""
    if attr == "colour" or attr == "material" or attr == "finish":
        words = ENUM_WORDS[attr][v][lang]
        return words[int(r.integers(0, len(words)))]
    if attr == "socket":
        return str(v)
    if attr == "colour_temp_k":
        if r.random() < 0.5:
            return ENUM_WORDS["temperature"][v][lang][0]
        return f"{v}{sp}K"
    if attr == "voltage_v":
        if style == "words":
            return f"{_num(v, lang)} " + {"fr": "volts", "en": "volt", "de": "Volt", "es": "voltios", "it": "volt"}[lang]
        return f"{_num(v, lang)}{sp}V"
    if attr == "battery_ah":
        if style == "importer" or r.random() < 0.12:
            return f"{int(v * 1000)}{sp}mAh"
        txt = f"{v:.1f}"
        return f"{txt.replace('.', ',') if lang != 'en' else txt}{sp}Ah"
    if attr == "torque_nm":
        return f"{_num(v, lang)}{sp}Nm"
    if attr == "power_w":
        if v >= 1000 and r.random() < 0.25:
            return f"{_num(v / 1000, lang)}{sp}kW"
        return f"{_num(v, lang)}{sp}W"
    if attr == "pressure_bar":
        return f"{_num(v, lang)}{sp}bar" + ("s" if lang == "fr" and spaced else "")
    if attr == "lumen":
        return f"{_num(v, lang)}{sp}lm"
    if attr == "weight_g":
        if v >= 500 and r.random() < 0.5:
            return f"{_num(v / 1000, lang)}{sp}kg"
        return f"{_num(v, lang)}{sp}g"
    if attr == "volume_ml":
        if v < 1000 or r.random() < 0.15:
            return f"{_num(v, lang)}{sp}ml"
        return f"{_num(v / 1000, lang)}{sp}L"
    if attr == "pieces":
        pre, post = COUNT_WORDS[lang]
        u = r.random()
        if u < 0.4:
            return f"{pre} {v}"
        if u < 0.75:
            return f"{v} {post}"
        return f"x{v}"
    if attr == "sockets":
        return f"{v}{'-' if lang in ('en', 'de') else ' '}{OUTLET_WORDS[lang]}"
    if attr == "thread_m":
        return f"M{v}"
    if attr == "section_mm2":
        if r.random() < 0.45:
            return f"3G{_num(v, lang)}"
        return f"{_num(v, lang)}{sp}mm²"
    # lengths in millimetres
    mm = float(v)
    if imperial and attr in ("chuck_mm", "diameter_mm") and _frac(mm) and r.random() < 0.7:
        return _frac(mm)
    if slip:  # writes the millimetre number with a centimetre unit
        return f"{_num(mm, lang)}{sp}cm"
    if mm >= 10000 or (attr == "length_mm" and cat in ("tape_measure", "pvc_pipe", "extension_lead")):
        return f"{_num(mm / 1000, lang)}{sp}m"
    if attr in ("cut_width_mm", "blade_mm") and cat in ("lawn_mower", "hedge_trimmer") and r.random() < 0.7:
        return f"{_num(mm / 10, lang)}{sp}cm"
    if attr == "length_mm" and cat == "spirit_level" and r.random() < 0.6:
        return f"{_num(mm / 10, lang)}{sp}cm"
    if attr == "diameter_mm" and cat in ("pvc_pipe", "shower_head") and r.random() < 0.5:
        return f"Ø{_num(mm, lang)}" if cat == "pvc_pipe" else f"Ø{_num(mm / 10, lang)}{sp}cm"
    if attr in ("disc_mm", "blade_mm") and r.random() < 0.3:
        return f"Ø{_num(mm, lang)}{sp}mm"
    return f"{_num(mm, lang)}{sp}mm"


def spelled(attr: str, v, lang: str) -> str | None:
    """A value written in words, if this one can be ("vingt-cinq metres")."""
    words = NUMBER_WORDS[lang]
    if attr == "length_mm" and v >= 1000 and (v / 1000) in words:
        return f"{words[int(v / 1000)]} {UNIT_WORDS['metre'][lang]}"
    if attr == "voltage_v" and v in words:
        return f"{words[int(v)]} {UNIT_WORDS['volt'][lang]}"
    if attr == "pieces" and v in words:
        return f"{words[int(v)]} {UNIT_WORDS['piece'][lang]}"
    if attr == "sockets" and v in words:
        return f"{words[int(v)]} {UNIT_WORDS['outlet'][lang]}"
    if attr == "volume_ml" and v >= 1000 and (v / 1000) in words:
        return f"{words[int(v / 1000)]} {UNIT_WORDS['litre'][lang]}"
    return None


# Numbers in titles that pass a plausibility check for the wrong attribute: a hose's outer diameter, the screw size a
# wall plug takes, a pressure washer's nominal pressure next to its maximum.
TITLE_DISTRACTORS = {
    "garden_hose": {"fr": "ext. {} mm", "en": "outer {} mm", "de": "aussen {} mm", "es": "ext. {} mm", "it": "est. {} mm"},
    "wall_plug": {"fr": "pour vis {} mm", "en": "for {} mm screws", "de": "fuer {} mm Schrauben", "es": "para tornillo {} mm", "it": "per viti {} mm"},
    "pressure_washer": {"fr": "nominale {} bar", "en": "rated {} bar", "de": "Nenndruck {} bar", "es": "nominal {} bar", "it": "nominale {} bar"},
    "cordless_drill": {"fr": "+ forets {} mm", "en": "+ {} mm bits", "de": "+ Bohrer {} mm", "es": "+ brocas {} mm", "it": "+ punte {} mm"},
}


def _title_distractor(p: "Product", lang: str, r: np.random.Generator) -> str | None:
    t = TITLE_DISTRACTORS.get(p.category)
    if t is None:
        return None
    if p.category == "garden_hose":
        v = {13: 19, 15: 20, 19: 25}[int(p.attrs["diameter_mm"])]
    elif p.category == "wall_plug":
        v = {5: 4, 6: 5, 8: 6, 10: 8, 12: 10}[int(p.attrs["diameter_mm"])]
    elif p.category == "pressure_washer":
        v = int(p.attrs["pressure_bar"]) - 20
    else:
        v = [6, 8, 10][int(r.integers(0, 3))]
    return t[lang].format(_num(v, lang))


def _pair(cat: str, a: dict, lang: str, style: str) -> str | None:
    """Dimension pairs sellers write as one token: 4x40 screws, M8x40 bolts, 30x60 cm tiles."""
    sp = " " if style in ("spaced", "words") else ""
    if cat == "wood_screw":
        return f"{_num(a['diameter_mm'], lang)}x{_num(a['length_mm'], lang)}{sp}mm"
    if cat == "wall_plug":
        return f"{_num(a['diameter_mm'], lang)}x{_num(a['length_mm'], lang)}"
    if cat == "bolt":
        return f"M{a['thread_m']}x{_num(a['length_mm'], lang)}"
    if cat == "floor_tile":
        if style in ("compact", "importer"):
            return f"{_num(a['width_mm'], lang)}x{_num(a['height_mm'], lang)}{sp}mm"
        return f"{_num(a['width_mm'] / 10, lang)}x{_num(a['height_mm'] / 10, lang)}{sp}cm"
    return None


PAIRED = {"wood_screw": ("diameter_mm", "length_mm"), "wall_plug": ("diameter_mm", "length_mm"),
          "bolt": ("thread_m", "length_mm"), "floor_tile": ("width_mm", "height_mm")}

# Numbers that look like attributes but are not: weight of a drill, "equivalent 60 W" on a bulb, a mower's grass bag.
DISTRACTORS = {
    "cordless_drill": [("Poids", "Weight", "Gewicht", "Peso", "Peso", lambda r: f"{1.2 + 0.1 * int(r.integers(0, 6)):.1f} kg")],
    "impact_driver": [("Poids", "Weight", "Gewicht", "Peso", "Peso", lambda r: f"{1.1 + 0.1 * int(r.integers(0, 5)):.1f} kg")],
    "led_bulb": [("Equivalent", "Equivalent", "Entspricht", "Equivalente", "Equivalente", lambda r: f"{[40, 60, 75, 100][int(r.integers(0, 4))]} W")],
    "lawn_mower": [("Bac", "Grass box", "Fangkorb", "Recogedor", "Cesto", lambda r: f"{[30, 35, 40, 45][int(r.integers(0, 4))]} L")],
    "pressure_washer": [("Debit", "Flow", "Foerdermenge", "Caudal", "Portata", lambda r: f"{[360, 400, 440, 500][int(r.integers(0, 4))]} l/h")],
    "garden_hose": [("Raccord", "Connector", "Anschluss", "Racor", "Raccordo", lambda r: '3/4"')],
    "angle_grinder": [("Vitesse", "Speed", "Drehzahl", "Velocidad", "Velocita", lambda r: f"{[11000, 12000, 6600][int(r.integers(0, 3))]} tr/min")],
    "wall_paint": [("Rendement", "Coverage", "Ergiebigkeit", "Rendimiento", "Resa", lambda r: f"{[10, 12, 14][int(r.integers(0, 3))]} m²/L")],
}
_LANG_IX = {"fr": 0, "en": 1, "de": 2, "es": 3, "it": 4}


# ------------------------------------------------------------------------------------------------------ build


def _products(cfg: dict, seed: int) -> list[Product]:
    r = rng(seed, "products")
    out: list[Product] = []
    weeks = cfg["weeks"]
    fam = 0
    used_codes: set[str] = set()
    for cat in CATEGORIES:
        n_fam = int(cfg["families_per_category"] * (0.6 + 0.8 * r.random()))
        for _ in range(n_fam):
            fam += 1
            brand = BRANDS[cat.parent][int(r.integers(0, len(BRANDS[cat.parent])))]
            while True:
                base = f"{brand[:2].upper()}-{int(r.integers(10, 99))}{chr(65 + int(r.integers(0, 26)))}{int(r.integers(1, 9))}"
                if base not in used_codes:
                    used_codes.add(base)
                    break
            shared = {a.name: a.values[int(r.integers(0, len(a.values)))] for a in cat.attrs}
            keys = [a for a in cat.attrs if a.key and a.dim not in ("colour", "material", "finish")]
            n_var = 1 + int(r.random() < cfg["variant_rate"]) + int(r.random() < cfg["variant_rate"] / 2)
            vary = keys[int(r.integers(0, len(keys)))] if keys else None
            used: set = set()
            week = 0 if r.random() < cfg["existing_share"] else int(r.integers(1, weeks + 1))
            for v in range(n_var):
                attrs = dict(shared)
                if vary is not None and v > 0:
                    choices = [x for x in vary.values if x not in used]
                    if not choices:
                        break
                    attrs[vary.name] = choices[int(r.integers(0, len(choices)))]
                if vary is not None:
                    used.add(attrs[vary.name])
                suffix = "" if v == 0 else f"-K{v + 1}"
                vweek = week if v == 0 or r.random() < 0.7 else int(r.integers(max(week, 1), weeks + 1))
                out.append(Product(len(out), cat.code, fam, brand, base + suffix, base, gtin13(r), attrs, vweek))
    return out


def _sellers(cfg: dict, seed: int) -> list[Seller]:
    r = rng(seed, "sellers")
    out: list[Seller] = []
    langs = list(cfg["lang_mix"].keys())
    p = np.array(list(cfg["lang_mix"].values()), dtype=float)
    p /= p.sum()
    styles = ["compact", "spaced", "words", "imperial"]
    for _ in range(cfg["sellers"]):
        lang = langs[int(r.choice(len(langs), p=p))]
        out.append(Seller(len(out), lang, styles[int(r.integers(0, 4))], float(r.uniform(0.3, 0.9)), float(r.uniform(0.4, 0.9)),
                          float(r.uniform(0.2, 0.8)), float(r.uniform(0.3, 0.9)), float(r.uniform(0.0, 0.9)),
                          float(r.uniform(0.0, 0.15)), float(r.uniform(0.02, 0.2)), float(r.uniform(0.0, 0.05)),
                          False, 0, "established", float(r.uniform(0.0, 0.35)), float(r.uniform(0.0, 0.04))))
    for _ in range(cfg["importers"]):
        lang = ["de", "it", "es"][int(r.integers(0, 3))]
        out.append(Seller(len(out), lang, "importer", 0.15, 0.95, 0.9, 0.5, 0.6, float(r.uniform(0.1, 0.3)),
                          float(r.uniform(0.15, 0.3)), 0.06, True, cfg["wave_week"], "importer", 0.0, 0.03))
    return out


IMPORTER_ABBR = {"cordless_drill": "AKKU-BS", "impact_driver": "AKKU-SS", "angle_grinder": "WS", "circular_saw": "HKS",
                 "jigsaw": "STS", "wood_screw": "SPAX-TYP", "wall_plug": "DUEB", "bolt": "SKS DIN933",
                 "led_bulb": "LED-LM", "garden_hose": "GS-SCHL", "hedge_trimmer": "AKKU-HS", "lawn_mower": "RM-EL",
                 "pressure_washer": "HDR", "wall_paint": "DISP", "floor_tile": "FSZ", "extension_lead": "SDL",
                 "electric_cable": "NYM-J", "pvc_pipe": "KG-ROHR", "mixer_tap": "EHM", "shower_head": "KOPFBR",
                 "hammer": "HAM", "spirit_level": "WW", "tape_measure": "RM"}


def _render(p: Product, s: Seller, cfg: dict, r: np.random.Generator) -> tuple[str, str, dict, dict]:
    cat: Category = BY_CODE[p.category]
    lang = s.lang
    shown = dict(p.attrs)
    wrong: set[str] = set()
    for a in cat.attrs:
        if a.key and a.dim not in ("colour", "material", "finish") and r.random() < s.value_err:
            others = [x for x in a.values if x != p.attrs[a.name]]
            shown[a.name] = others[int(r.integers(0, len(others)))]
            wrong.add(a.name)
    p = Product(p.pid, p.category, p.family, p.brand, p.code, p.base_code, p.gtin, shown, p.week)
    nouns = cat.nouns[lang]
    noun = IMPORTER_ABBR[cat.code] if s.cohort == "importer" and r.random() < 0.7 else nouns[int(r.integers(0, len(nouns)))]
    in_text: dict = {}
    title_bits: list[str] = []
    pair = _pair(cat.code, p.attrs, lang, s.style)
    pair_in_title = pair is not None and r.random() < s.title_attrs
    for a in cat.attrs:
        if a.dim in ("colour", "material", "finish"):
            if r.random() < a.in_text * 0.5:
                title_bits.append(render_value(cat.code, a.name, p.attrs[a.name], lang, s.style, r))
                in_text[a.name] = True
            continue
        if cat.code in PAIRED and a.name in PAIRED[cat.code]:
            if pair_in_title:
                in_text[a.name] = True
            continue
        if a.key and r.random() < s.title_attrs * a.in_text:
            slip = a.dim == "length" and a.name in ("length_mm", "diameter_mm") and cat.code in ("wood_screw", "wall_plug") and r.random() < s.unit_slip
            title_bits.append(render_value(cat.code, a.name, p.attrs[a.name], lang, s.style, r, slip=slip))
            in_text[a.name] = not slip
    if pair_in_title:
        title_bits.insert(0, pair)
    if r.random() < 0.45:
        d = _title_distractor(p, lang, r)
        if d:
            title_bits.append(d)
    parts = [p.brand, noun]
    if r.random() < s.code_rate:
        parts.append(p.code if r.random() < s.full_code else p.base_code)
    parts += title_bits
    if p.attrs.get("battery_ah") and len(p.code) > len(p.base_code) and r.random() < 0.4:
        parts.append(KIT_WORDS[lang])
    if r.random() < 0.35:
        f = FILLER[lang]
        parts.append(f[int(r.integers(0, len(f)))])
    if s.cohort != "importer":
        r.shuffle(parts[2:])
    title = " ".join(str(x) for x in parts)
    if s.caps:
        title = title.upper()

    desc_lines: list[str] = []
    if r.random() < s.desc_rate:
        for a in cat.attrs:
            if in_text.get(a.name) and r.random() < 0.5:
                continue
            if r.random() < a.in_text:
                v = render_value(cat.code, a.name, p.attrs[a.name], lang, s.style, r)
                if r.random() < s.wordy:
                    v = spelled(a.name, p.attrs[a.name], lang) or v
                desc_lines.append(f"{LABELS[a.name][lang]}: {v}")
                in_text[a.name] = True
        for d in DISTRACTORS.get(cat.code, []):
            if r.random() < 0.6:
                val = d[5](r)
                if lang != "en":
                    val = val.replace(".", ",")
                desc_lines.append(f"{d[_LANG_IX[lang]]}: {val}")
        r.shuffle(desc_lines)
    written_wrong = {}
    for a in wrong:  # the seller wrote a value, but not the true one
        if in_text.get(a):
            in_text[a] = False
            written_wrong[a] = shown[a]
    return title, " | ".join(desc_lines), in_text, written_wrong


def build(cfg: dict, seed: int) -> World:
    products = _products(cfg, seed)
    sellers = _sellers(cfg, seed)
    r = rng(seed, "listings")
    weeks, wave = cfg["weeks"], cfg["wave_week"]
    estab = [s for s in sellers if s.cohort == "established"]
    importers = [s for s in sellers if s.cohort == "importer"]
    popularity = r.pareto(1.6, len(products)) + 1
    listings: list[Listing] = []
    by_fam: dict[int, list[Product]] = {}
    for p in products:
        by_fam.setdefault(p.family, []).append(p)
    for p in products:
        k = 1 + min(int(r.geometric(cfg["listing_geom_p"])) - 1, cfg["max_listings_per_product"] - 1)
        k = min(k + int(popularity[p.pid] > 4), cfg["max_listings_per_product"])
        chosen: set[int] = set()
        for j in range(k):
            if p.week == 0:
                week = 0 if (j == 0 or r.random() < cfg["history_listing_share"]) else int(r.integers(1, weeks + 1))
            else:
                week = p.week if j == 0 else int(r.integers(p.week, weeks + 1))
            pool = estab
            if week >= wave and r.random() < cfg["importer_share_after_wave"]:
                pool = importers
            s = pool[int(r.integers(0, len(pool)))]
            if s.sid in chosen:
                continue
            chosen.add(s.sid)
            title, desc, in_text, written_wrong = _render(p, s, cfg, r)
            cat = BY_CODE[p.category]
            seller_cat = p.category
            if cat.confusable and r.random() < s.cat_wrong:
                seller_cat = cat.confusable[int(r.integers(0, len(cat.confusable)))]
            gtin = None
            if r.random() < s.gtin_rate:
                gtin = p.gtin
                sibs = [q for q in by_fam[p.family] if q.pid != p.pid]
                if sibs and r.random() < s.gtin_wrong:
                    gtin = sibs[int(r.integers(0, len(sibs)))].gtin
            image = {}
            if r.random() < cfg["photo_rate"]:
                image = {a.name: p.attrs[a.name] for a in cat.attrs if a.visual}
            listings.append(Listing(len(listings), s.sid, p.pid, week, title, desc, seller_cat, gtin, image, s.lang, in_text,
                                    written_wrong))
    return World(seed, products, sellers, listings, weeks, wave)


def langs() -> tuple[str, ...]:
    return LANGS
