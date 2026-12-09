from scr.resolve.models import snap
from scr.resolve.parse import ATTR_DIM, mentions
from scr.world.catalogue import build, gtin_valid


def test_world_is_deterministic(cfgs):
    a, b = build(cfgs[0], 5), build(cfgs[0], 5)
    assert [x.title for x in a.listings[:200]] == [x.title for x in b.listings[:200]]


def test_gtins_are_valid(world):
    assert all(gtin_valid(p.gtin) for p in world.products)


def test_written_values_can_be_read_back(world):
    """A value the world says is written in the text is there for a parser to find (unless spelled out in words)."""
    hit = tot = 0
    for lst in world.listings[:3000]:
        p = world.products[lst.pid]
        ms = mentions(lst.title, lst.description)
        for a, written in lst.in_text.items():
            if not written:
                continue
            tot += 1
            hit += any(m.dim == ATTR_DIM[a] and snap(p.category, a, m.value)[0] == p.attrs[a] for m in ms)
    assert hit / tot > 0.93


def test_importers_arrive_in_the_wave_week(world):
    imp = [x for x in world.listings if world.sellers[x.sid].cohort == "importer"]
    assert imp and min(x.week for x in imp) == world.wave_week
