"""
The weekly catalogue run as plain functions, so the Airflow DAG stays thin and every step is testable without
Airflow. Each task reads and writes JSON under a run directory (S3 in production, a local folder here).
"""
from __future__ import annotations

import json
from pathlib import Path

import yaml


def _load(root: Path):
    w = yaml.safe_load((root / "configs/world.yml").read_text())
    c = yaml.safe_load((root / "configs/resolver.yml").read_text())
    return w, c


def extract_new_listings(root: Path, run_dir: Path, week: int, seed: int | None = None) -> int:
    """Pull the week's new listings (Snowflake in production) into the run directory."""
    from scr.world.catalogue import build

    w, _ = _load(root)
    world = build(w, seed if seed is not None else w["seeds"]["dev"])
    rows = [{"lid": x.lid, "sid": x.sid, "title": x.title, "description": x.description, "seller_category": x.seller_category,
             "gtin": x.gtin} for x in world.listings if x.week == week]
    run_dir.mkdir(parents=True, exist_ok=True)
    (run_dir / "listings.json").write_text(json.dumps(rows))
    return len(rows)


def resolve_listings(root: Path, run_dir: Path) -> dict:
    """Categorise and extract with the small models; anything unsure is marked for the reader."""
    from scr.service.engine import Engine

    eng = Engine.from_reviewed_catalogue(root)
    rows = json.loads((run_dir / "listings.json").read_text())
    out = [{"lid": r["lid"], **eng.resolve(r["title"], r["description"], r["seller_category"])} for r in rows]
    (run_dir / "resolved.json").write_text(json.dumps(out))
    routes = {}
    for o in out:
        routes[o["route"]] = routes.get(o["route"], 0) + 1
    return routes


def quality_report(run_dir: Path, max_reader_share: float = 0.7) -> dict:
    """Fail the run if the share sent to the reader jumps: a new seller style or a broken parser, not a normal week."""
    out = json.loads((run_dir / "resolved.json").read_text())
    share = sum(o["route"] != "publish" for o in out) / max(len(out), 1)
    report = {"listings": len(out), "reader_share": round(share, 4), "ok": share <= max_reader_share}
    (run_dir / "quality.json").write_text(json.dumps(report))
    if not report["ok"]:
        raise RuntimeError(f"reader share {share:.0%} above {max_reader_share:.0%}: check new sellers before publishing")
    return report
