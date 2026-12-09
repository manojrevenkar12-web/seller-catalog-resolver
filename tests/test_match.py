import numpy as np

from scr.resolve.match import Clusters, Node, conflict, enrich, settled
from scr.world.catalogue import gtin_valid


def node(i, facets, fixed=False, cat="cordless_drill"):
    return Node(i, cat, facets, None, "voltrex", "vo-12a3", None, i, fixed)


def test_gtin_checksum():
    assert gtin_valid("4006381333931")
    assert not gtin_valid("4006381333932")


def test_conflicting_facets_block_a_merge():
    nodes = [node(0, {"voltage_v": 18, "battery_ah": 2.0}, True), node(1, {"voltage_v": 18, "battery_ah": 4.0})]
    C = Clusters(nodes, [7, -1])
    assert C.would_conflict(0, 1)
    assert conflict({"a": 1}, {"a": 2}) == 1


def test_new_listings_merge_only_when_every_numeric_facet_agrees():
    nodes = [node(0, {"voltage_v": 18}), node(1, {"voltage_v": 18})]
    C = Clusters(nodes, [-1, -1])
    assert not settled(C, 0, 1, nodes)  # battery unknown: could be the 2.0 Ah or the 4.0 Ah kit
    nodes = [node(0, {"voltage_v": 18, "battery_ah": 4.0}), node(1, {"voltage_v": 18, "battery_ah": 4.0})]
    assert settled(Clusters(nodes, [-1, -1]), 0, 1, nodes)


def test_enrichment_fills_only_from_the_reviewed_page():
    nodes = [node(0, {"voltage_v": 18, "battery_ah": 4.0}, True), node(1, {"voltage_v": 18})]
    out, st = enrich(nodes, [0, 0])
    assert out[1]["battery_ah"] == 4.0 and st["facets_filled"] == 1
    nodes = [node(0, {"voltage_v": 18}), node(1, {"voltage_v": 18, "battery_ah": 4.0})]
    out, _ = enrich(nodes, [0, 0])
    assert "battery_ah" not in out[0]  # no reviewed page in the cluster: nothing is filled
    assert np.isfinite(len(out))
