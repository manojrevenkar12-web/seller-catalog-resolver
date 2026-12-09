"""HTTP API. `uvicorn scr.service.app:app`."""
from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from scr.service.engine import Engine
from scr.world.taxonomy import CATEGORIES

# Where configs/ lives: the repository in development, /app in the container.
ROOT = Path(os.environ.get("SCR_ROOT", Path(__file__).resolve().parents[3])).resolve()
app = FastAPI(title="seller-catalog-resolver", version="0.1.0")


class ListingIn(BaseModel):
    title: str = Field(min_length=3, max_length=400)
    description: str = Field(default="", max_length=8000)
    seller_category: str = ""


@lru_cache(maxsize=1)
def engine() -> Engine:
    return Engine.from_reviewed_catalogue(ROOT)


@app.get("/healthz")
def healthz() -> dict:
    return {"ok": True}


@app.get("/v1/taxonomy")
def taxonomy() -> list[dict]:
    return [{"code": c.code, "parent": c.parent, "key_facets": [a.name for a in c.attrs if a.key]} for c in CATEGORIES]


@app.post("/v1/listings:resolve")
def resolve(x: ListingIn) -> dict:
    if not x.title.strip():
        raise HTTPException(422, "title is empty")
    return engine().resolve(x.title, x.description, x.seller_category)
