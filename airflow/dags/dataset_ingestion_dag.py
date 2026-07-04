"""Scheduled ingestion DAG.

Every 2 minutes: find datasets in status `uploaded`, then run the PySpark
ETL for each (clean -> staged parquet -> Postgres staging -> star schema).
The ETL package lives in /opt/spark-jobs (mounted; on PYTHONPATH via compose).
"""
import sys
from datetime import datetime, timedelta

from airflow.decorators import dag, task
from airflow.exceptions import AirflowFailException

sys.path.insert(0, "/opt/spark-jobs")

DEFAULT_ARGS = {
    "owner": "dataflow",
    "retries": 1,
    "retry_delay": timedelta(minutes=1),
}


@dag(
    dag_id="dataset_ingestion",
    description="Ingest uploaded datasets: Spark clean -> staging -> star schema",
    schedule="*/2 * * * *",
    start_date=datetime(2026, 1, 1),
    catchup=False,
    max_active_runs=1,
    default_args=DEFAULT_ARGS,
    tags=["dataflow", "etl"],
)
def dataset_ingestion():
    @task
    def find_pending() -> list[str]:
        from dataflow_etl.config import EtlConfig
        from dataflow_etl.pipeline import find_pending_datasets

        return find_pending_datasets(EtlConfig())

    @task
    def process(dataset_id: str) -> dict:
        from dataflow_etl.config import EtlConfig
        from dataflow_etl.pipeline import process_dataset

        result = process_dataset(dataset_id, EtlConfig(), triggered_by="airflow")
        if result["status"] != "success":
            raise AirflowFailException(
                f"Dataset {dataset_id} failed: {result.get('error', 'unknown error')}"
            )
        return result

    process.expand(dataset_id=find_pending())


dataset_ingestion()
