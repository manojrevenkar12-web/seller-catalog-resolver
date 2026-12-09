import pytest

from scr.resolve.models import snap
from scr.resolve.parse import mentions


def dims(title, desc=""):
    return {(m.dim, m.value) for m in mentions(title, desc)}


@pytest.mark.parametrize("text,expect", [
    ("perceuse 18V 2,0Ah", {("voltage", 18.0), ("charge", 2.0)}),
    ("Akku 5000mAh", {("charge", 5.0)}),
    ("meuleuse 1,2 kW", {("power", 1200.0)}),
    ("tuyau 1/2\" 25 m", {("length", 12.7), ("length", 25000.0)}),
    ("cable 3G2,5 50M", {("section", 2.5), ("length", 50000.0)}),
    ("boulons M8x40 lot de 50", {("thread", 8.0), ("length", 40.0), ("count", 50.0)}),
    ("carrelage 30x60 cm", {("length", 300.0), ("length", 600.0)}),
    ("peinture 2,5 L", {("volume", 2500.0)}),
])
def test_units_become_canonical(text, expect):
    assert expect <= dims(text)


def test_model_codes_are_not_dimensions():
    assert ("length", 67.0) not in dims("Ceramo DISP CE-67X8 1L")
    assert ("count", 8.0) not in dims("Ceramo DISP CE-67X8 1L")


def test_material_in_category_noun_is_ignored():
    got = {m.value for m in mentions("Ancora viti per legno 4x60 inox", "") if m.dim == "material"}
    assert got == {"stainless"}


def test_warm_white_is_2700_kelvin():
    assert ("temperature", 2700.0) in dims("ampoule LED E27 blanc chaud")


def test_snap_and_unit_slip():
    assert snap("wood_screw", "length_mm", 40.2) == (40, "ok")
    assert snap("wood_screw", "length_mm", 400) == (40, "unit_slip_fixed")
    assert snap("cordless_drill", "voltage_v", 24)[0] is None
    assert snap("garden_hose", "diameter_mm", 12.7) == (13, "ok")
