from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="session")
def cfgs():
    return yaml.safe_load((ROOT / "configs/world.yml").read_text()), yaml.safe_load((ROOT / "configs/resolver.yml").read_text())


@pytest.fixture(scope="session")
def world(cfgs):
    from scr.world.catalogue import build

    return build(cfgs[0], cfgs[0]["seeds"]["dev"])


@pytest.fixture(scope="session")
def engine():
    from scr.service.engine import Engine

    return Engine.from_reviewed_catalogue(ROOT)
