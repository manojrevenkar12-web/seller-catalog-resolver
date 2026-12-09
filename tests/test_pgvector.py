import os

import numpy as np
import pytest

DSN = os.environ.get("PG_DSN")


@pytest.mark.skipif(not DSN, reason="needs a pgvector database (PG_DSN); runs in CI")
def test_nearest_neighbours_in_category():
    from scr.resolve.match import Embedder
    from scr.store.pgvector import ListingStore

    s = ListingStore(DSN)
    s.migrate()
    s.conn.execute("TRUNCATE listing CASCADE")
    titles = ["Voltrex perceuse visseuse 18V 4,0Ah", "Voltrex Akku-Bohrschrauber 18V 4,0Ah", "Fixano vis a bois 4x40"]
    cats = ["cordless_drill", "cordless_drill", "wood_screw"]
    E = Embedder()(titles)
    for i, (c, e) in enumerate(zip(cats, E)):
        s.upsert(i, i, c, {}, None, e)
    got = s.nearest(0, "cordless_drill", E[0], k=5)
    assert [g[0] for g in got] == [1]
    assert abs(got[0][1] - float(E[0] @ E[1])) < 1e-3
    assert np.isfinite(got[0][1])
