"""
Airflow DAG for the weekly catalogue run. Thin by design: every task is a function in `tasks.py`.

extract_new_listings -> resolve_listings -> quality_report -> [match_and_enrich, reader_batch] -> publish -> retrain
"""
from __future__ import annotations

from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
RUNS = ROOT / "runs"

try:  # Airflow is optional; the functions run without it
    from airflow import DAG
    from airflow.operators.python import PythonOperator
except ImportError:  # pragma: no cover
    DAG = None

TASK_IDS = ("extract_new_listings", "resolve_listings", "quality_report", "reader_batch", "match_and_enrich", "publish", "retrain")

if DAG is not None:  # pragma: no cover - parsed by Airflow
    from scr.pipeline import tasks

    def _run_dir(ds: str) -> Path:
        return RUNS / ds

    with DAG("catalogue_resolver_weekly", start_date=datetime(2026, 1, 5), schedule="0 3 * * MON", catchup=False,
             default_args={"retries": 2}, tags=["catalogue", "ml"]) as dag:
        extract = PythonOperator(task_id="extract_new_listings",
                                 python_callable=lambda ds, **_: tasks.extract_new_listings(ROOT, _run_dir(ds), week=1))
        resolve = PythonOperator(task_id="resolve_listings", python_callable=lambda ds, **_: tasks.resolve_listings(ROOT, _run_dir(ds)))
        quality = PythonOperator(task_id="quality_report", python_callable=lambda ds, **_: tasks.quality_report(_run_dir(ds)))
        reader = PythonOperator(task_id="reader_batch", python_callable=lambda **_: None)       # batch LLM/VLM calls (vLLM or API)
        match = PythonOperator(task_id="match_and_enrich", python_callable=lambda **_: None)    # pgvector candidates, pair model, guards
        publish = PythonOperator(task_id="publish", python_callable=lambda **_: None)           # write facets and page links to Snowflake
        retrain = PythonOperator(task_id="retrain", python_callable=lambda **_: None)           # small models on reviewed + agreed rows
        extract >> resolve >> quality >> [reader, match] >> publish >> retrain
