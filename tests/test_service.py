from fastapi.testclient import TestClient


def test_resolve_endpoint(engine, monkeypatch):
    from scr.service import app as appmod

    monkeypatch.setattr(appmod, "engine", lambda: engine)
    c = TestClient(appmod.app)
    assert c.get("/healthz").json() == {"ok": True}
    r = c.post("/v1/listings:resolve", json={"title": "Fixano vis a bois 4x40 lot de 200 inox"}).json()
    assert r["category"]["code"] == "wood_screw"
    assert r["facets"]["diameter_mm"]["value"] == 4.0 and r["facets"]["length_mm"]["value"] == 40
    assert c.post("/v1/listings:resolve", json={"title": ""}).status_code == 422


def test_unsure_listing_is_not_guessed(engine):
    r = engine.resolve("Kraftmann perceuse visseuse", "")
    assert r["route"] == "publish" or r["open"] or r["missing"]
    assert "voltage_v" not in r["facets"]  # nothing in the text says the voltage
