"""Airflow DAG: generate yesterday's usage file, then validate + load it."""
from datetime import datetime, timedelta

from airflow import DAG
from airflow.operators.python import PythonOperator

from pipeline.config import DB_URL, RAW_DIR
from pipeline.etl import run
from pipeline.generate_data import generate_day


def _generate(ds, **_):
    day = datetime.strptime(ds, "%Y-%m-%d").date()
    return generate_day(day, RAW_DIR)


def _load(ti, **_):
    path = ti.xcom_pull(task_ids="generate_usage_file")
    report = run(path, DB_URL)
    return report.__dict__


with DAG(
    dag_id="daily_usage_pipeline",
    start_date=datetime(2026, 1, 1),
    schedule="@daily",
    catchup=False,
    default_args={"retries": 2, "retry_delay": timedelta(minutes=5)},
    tags=["etl", "telecom"],
) as dag:
    generate = PythonOperator(task_id="generate_usage_file", python_callable=_generate)
    load = PythonOperator(task_id="validate_transform_load", python_callable=_load)
    generate >> load
