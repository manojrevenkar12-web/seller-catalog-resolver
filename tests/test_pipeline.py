import ast
from pathlib import Path

from scr.pipeline import tasks

ROOT = Path(__file__).resolve().parents[1]


def test_weekly_tasks_run_end_to_end(tmp_path):
    n = tasks.extract_new_listings(ROOT, tmp_path, week=1)
    assert n > 100
    routes = tasks.resolve_listings(ROOT, tmp_path)
    assert sum(routes.values()) == n
    rep = tasks.quality_report(tmp_path)
    assert rep["ok"]


def test_dag_declares_every_task():
    from scr.pipeline.dag import TASK_IDS

    src = (ROOT / "src/scr/pipeline/dag.py").read_text()
    ids = {n.value for n in ast.walk(ast.parse(src)) if isinstance(n, ast.Constant) and isinstance(n.value, str)}
    assert set(TASK_IDS) <= ids
