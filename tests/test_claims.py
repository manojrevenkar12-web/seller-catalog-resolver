import json
from pathlib import Path

import yaml

from scr.study.claims import evaluate

ROOT = Path(__file__).resolve().parents[1]


def test_claims_reference_real_numbers():
    r = json.loads((ROOT / "results/dev.json").read_text())
    claims = yaml.safe_load((ROOT / "configs/claims.yml").read_text())["claims"]
    ev = evaluate(r, claims)
    assert len(ev) == len(claims) and all(c["checks"] for c in ev)
