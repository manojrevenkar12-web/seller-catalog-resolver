"""
The large model the resolver calls when the small ones are unsure: an LLM reads the listing text, a VLM also reads the
photo. Both return a category and attribute values. Neither decides anything; `route.py` checks every value against the
text (or the photo) and the schema before it can be published.

`SimReader` stands in for the model in the study. Its accuracy depends on what the listing actually contains, which
the simulation knows: a value written in the text is read correctly most of the time; a value in a "4x40" pair is
sometimes swapped; a value that is only in the photo needs the VLM; a value that is nowhere is sometimes invented.
Every draw is keyed on (seed, listing, field), so two designs that call the reader on the same listing get the same
answer.

`OpenAIReader` is the production adapter (structured output against the category schema). It is not run in this
repository; its prompt and schema are tested for shape only.
"""
from __future__ import annotations

import json
from dataclasses import dataclass

import numpy as np

from scr.lib.keyed import tag, uniform
from scr.resolve.models import snap
from scr.resolve.parse import ATTR_DIM, Mention
from scr.world.catalogue import PAIRED, Listing, Product
from scr.world.taxonomy import BY_CODE, CODES


@dataclass
class Reading:
    category: str
    attrs: dict
    used_vision: bool
    cost_eur: float


class SimReader:
    def __init__(self, cfg: dict, seed: int):
        self.c = cfg["reader"]
        self.seed = seed

    def _u(self, lid: int, *what) -> float:
        return float(uniform(tag(self.seed, "reader", *what), np.array([lid]))[0])

    def read(self, lst: Listing, truth: Product, ms: list[Mention], vision: bool, importer: bool) -> Reading:
        c = self.c
        cat = BY_CODE[truth.category]
        hard = bool(cat.confusable) and (lst.seller_category != truth.category or importer)
        acc = c["category_accuracy_hard"] if hard else c["category_accuracy"]
        if self._u(lst.lid, "cat") < acc:
            got_cat = truth.category
        else:
            pool = list(cat.confusable) or [x for x in CODES if x != truth.category]
            got_cat = pool[int(self._u(lst.lid, "catpick") * len(pool))]
        attrs: dict = {}
        for a in cat.attrs:
            u = self._u(lst.lid, "attr", a.name)
            others = [x for x in a.values if x != truth.attrs[a.name]]
            wrong = others[int(self._u(lst.lid, "wrongpick", a.name) * len(others))] if others else None
            if a.name in lst.written_wrong:  # the text says something else; the model reads the text
                attrs[a.name] = lst.written_wrong[a.name] if u < c["attr_accuracy_written"] else wrong
            elif lst.in_text.get(a.name):
                acc_a = c["attr_accuracy_paired"] if truth.category in PAIRED and a.name in PAIRED[truth.category] else c["attr_accuracy_written"]
                if u < acc_a:
                    attrs[a.name] = truth.attrs[a.name]
                else:  # confuses it with another number of the same kind in the text, if there is one
                    alt = [snap(truth.category, a.name, m.value)[0] for m in ms if m.dim == ATTR_DIM[a.name]]
                    alt = [x for x in alt if x is not None and x != truth.attrs[a.name]]
                    attrs[a.name] = alt[0] if alt else wrong
            elif vision and a.visual and a.name in lst.image:
                attrs[a.name] = truth.attrs[a.name] if u < c["visual_accuracy"] else wrong
            else:
                attrs[a.name] = wrong if u < c["hallucination_when_absent"] else None
        cost = c["text_cost_eur"] + (c["vision_cost_eur"] if vision and lst.image else 0.0)
        return Reading(got_cat, attrs, vision and bool(lst.image), cost)


# ------------------------------------------------------------------------------------------- production adapter


def schema_for(category_codes: tuple[str, ...] = CODES) -> dict:
    """JSON schema for structured output: one category, then every attribute of every category as nullable."""
    props: dict = {"category": {"type": "string", "enum": list(category_codes)}}
    names = sorted({a.name for c in category_codes for a in BY_CODE[c].attrs})
    for n in names:
        props[n] = {"type": ["string", "number", "null"]}
    props["evidence"] = {"type": "object", "additionalProperties": {"type": "string"},
                         "description": "for each attribute returned, the exact words in the listing it was read from"}
    return {"type": "object", "properties": props, "required": ["category"] + names + ["evidence"], "additionalProperties": False}


PROMPT = """You read one marketplace listing for a DIY, home and garden catalogue.
Return the category code and every attribute you can read. Use canonical units: millimetres, volts, watts, ampere-hours,
newton-metres, grams, millilitres, bar, lumen, kelvin. For every value, quote the words in the listing you read it
from in `evidence`. If a value is not in the listing or the photo, return null. Do not guess from the brand or model.
"""


class OpenAIReader:  # pragma: no cover - needs a network and a key
    def __init__(self, model: str = "gpt-4o-mini", vision_model: str = "gpt-4o"):
        from openai import OpenAI

        self.client = OpenAI()
        self.model, self.vision_model = model, vision_model

    def read(self, lst: Listing, image_url: str | None = None) -> dict:
        content: list = [{"type": "text", "text": f"Title: {lst.title}\nDescription: {lst.description}\nSeller category: {lst.seller_category}"}]
        if image_url:
            content.append({"type": "image_url", "image_url": {"url": image_url}})
        resp = self.client.chat.completions.create(
            model=self.vision_model if image_url else self.model,
            messages=[{"role": "system", "content": PROMPT}, {"role": "user", "content": content}],
            response_format={"type": "json_schema", "json_schema": {"name": "listing", "schema": schema_for(), "strict": True}},
            temperature=0,
        )
        return json.loads(resp.choices[0].message.content)
