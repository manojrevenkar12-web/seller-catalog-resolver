"""
Candidate retrieval for matching, in Postgres with pgvector: the same three blocks `resolve/match.py` builds in numpy
(nearest neighbours in the published category, same GTIN, same model code). Tested against a real pgvector database in
CI (`PG_DSN`); skipped locally when no database is available.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

SQL_DIR = Path(__file__).parent / "sql"

NEAREST = """
SELECT listing_id, 1 - (embedding <=> %(q)s::vector) AS cosine
FROM listing
WHERE category = %(category)s AND listing_id <> %(self)s
ORDER BY embedding <=> %(q)s::vector
LIMIT %(k)s
"""

SAME_GTIN = "SELECT listing_id FROM listing WHERE gtin = %(gtin)s AND listing_id <> %(self)s"


def vec(x: np.ndarray) -> str:
    return "[" + ",".join(f"{v:.6f}" for v in x.tolist()) + "]"


class ListingStore:
    def __init__(self, dsn: str):
        import psycopg

        self.conn = psycopg.connect(dsn, autocommit=True)

    def migrate(self) -> None:
        for f in sorted(SQL_DIR.glob("*.sql")):
            self.conn.execute(f.read_text())

    def upsert(self, listing_id: int, seller_id: int, category: str, facets: dict, gtin: str | None, emb: np.ndarray) -> None:
        self.conn.execute(
            """INSERT INTO listing (listing_id, seller_id, category, facets, gtin, embedding)
               VALUES (%s, %s, %s, %s::jsonb, %s, %s::vector)
               ON CONFLICT (listing_id) DO UPDATE SET category = EXCLUDED.category, facets = EXCLUDED.facets,
                   gtin = EXCLUDED.gtin, embedding = EXCLUDED.embedding""",
            (listing_id, seller_id, category, json.dumps(facets), gtin, vec(emb)),
        )

    def nearest(self, listing_id: int, category: str, emb: np.ndarray, k: int = 8, ef_search: int = 80) -> list[tuple[int, float]]:
        with self.conn.transaction():
            self.conn.execute(f"SET LOCAL hnsw.ef_search = {int(ef_search)}")
            rows = self.conn.execute(NEAREST, {"q": vec(emb), "category": category, "self": listing_id, "k": k}).fetchall()
        return [(int(a), float(b)) for a, b in rows]

    def same_gtin(self, listing_id: int, gtin: str) -> list[int]:
        return [int(r[0]) for r in self.conn.execute(SAME_GTIN, {"gtin": gtin, "self": listing_id}).fetchall()]
