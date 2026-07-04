"""Reporting refresh DAG.

Hourly: refresh the warehouse reporting materialized views
(rpt_daily_revenue, rpt_category_revenue, rpt_region_revenue) so dashboards
read pre-aggregated data without hitting the fact tables.
"""
import sys
from datetime import datetime, timedelta

from airflow.decorators import dag, task

sys.path.insert(0, "/opt/spark-jobs")

DEFAULT_ARGS = {
    "owner": "dataflow",
    "retries": 2,
    "retry_delay": timedelta(minutes=2),
}


@dag(
    dag_id="reporting_refresh",
    description="Refresh warehouse reporting materialized views",
    schedule="@hourly",
    start_date=datetime(2026, 1, 1),
    catchup=False,
    max_active_runs=1,
    default_args=DEFAULT_ARGS,
    tags=["dataflow", "reporting"],
)
def reporting_refresh():
    @task
    def refresh_views() -> list[str]:
        from dataflow_etl.config import EtlConfig
        from dataflow_etl.warehouse import refresh_reporting_views

        return refresh_reporting_views(EtlConfig())

    refresh_views()


reporting_refresh()
