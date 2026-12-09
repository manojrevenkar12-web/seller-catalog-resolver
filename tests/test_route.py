from scr.resolve.parse import mentions
from scr.resolve.route import grounded
from scr.world.catalogue import Listing


def L(title, desc="", image=None, lang="fr"):
    return Listing(0, 0, 0, 1, title, desc, "cordless_drill", None, image or {}, lang, {})


def test_reader_value_must_be_in_the_text():
    lst = L("Voltrex perceuse visseuse 18V")
    ms = mentions(lst.title, lst.description)
    assert grounded("cordless_drill", "voltage_v", 18, ms, lst, vision=False) == "text"
    assert grounded("cordless_drill", "voltage_v", 12, ms, lst, vision=False) is None
    assert grounded("cordless_drill", "battery_ah", 2.0, ms, lst, vision=False) is None  # invented


def test_spelled_numbers_count_as_evidence():
    lst = L("Volto multiprise", "Prises: cinq prises")
    ms = mentions(lst.title, lst.description)
    assert grounded("extension_lead", "sockets", 5, ms, lst, vision=False) == "words"


def test_photo_is_evidence_only_for_visual_facets():
    lst = L("Voltrex perceuse", image={"colour": "green"})
    assert grounded("cordless_drill", "colour", "green", [], lst, vision=True) == "photo"
    assert grounded("cordless_drill", "voltage_v", 18, [], lst, vision=True) is None
