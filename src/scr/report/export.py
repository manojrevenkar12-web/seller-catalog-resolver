"""Write the dashboard's data file from results/ plus a handful of resolved example listings."""
from __future__ import annotations

import json
from pathlib import Path

import yaml

from scr.report.readme import MATCH_NAMES, NAMES


def _examples(root: Path, seed: int, n: int = 14) -> list[dict]:
    from scr.service.engine import Engine
    from scr.world.catalogue import build

    w = yaml.safe_load((root / "configs/world.yml").read_text())
    world = build(w, seed)
    eng = Engine.from_reviewed_catalogue(root)
    picks, seen = [], set()
    for lst in world.listings:
        p = world.products[lst.pid]
        if lst.week == 0 or p.category in seen:
            continue
        seen.add(p.category)
        picks.append(lst)
        if len(picks) >= n:
            break
    out = []
    for lst in picks:
        p = world.products[lst.pid]
        r = eng.resolve(lst.title, lst.description, lst.seller_category)
        out.append({"title": lst.title, "description": lst.description, "seller_category": lst.seller_category,
                    "language": lst.lang, "truth": {"category": p.category, "facets": {k: v for k, v in p.attrs.items()}},
                    "resolved": r})
    return out


def export(root: Path) -> None:
    res = root / "results"
    split = "heldout" if (res / "heldout.json").exists() else "dev"
    r = json.loads((res / f"{split}.json").read_text())
    cl = json.loads((res / f"claims-{split}.json").read_text()) if (res / f"claims-{split}.json").exists() else None
    data = {"split": split, "names": NAMES, "match_names": MATCH_NAMES, "results": r, "claims": cl,
            "examples": _examples(root, r["seed"])}
    out = root / "dashboard/public/data/results.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n")
