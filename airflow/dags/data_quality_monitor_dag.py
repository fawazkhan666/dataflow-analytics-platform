"""Data-quality monitoring DAG.

Daily: scan the last 24h of pipeline runs and the latest quality score per
dataset. Failed runs or scores below the threshold produce a summary that is
logged and (when ALERT_WEBHOOK_URL is set) pushed to the alert webhook.
"""
import json
import logging
import os
import sys
import urllib.request
from datetime import datetime, timedelta

from airflow.decorators import dag, task

sys.path.insert(0, "/opt/spark-jobs")

logger = logging.getLogger(__name__)

SCORE_THRESHOLD = 60

DEFAULT_ARGS = {
    "owner": "dataflow",
    "retries": 1,
    "retry_delay": timedelta(minutes=5),
}


@dag(
    dag_id="data_quality_monitor",
    description="Daily checks: failed runs + datasets below the quality threshold",
    schedule="@daily",
    start_date=datetime(2026, 1, 1),
    catchup=False,
    max_active_runs=1,
    default_args=DEFAULT_ARGS,
    tags=["dataflow", "quality"],
)
def data_quality_monitor():
    @task
    def collect_issues() -> dict:
        import psycopg2

        from dataflow_etl.config import EtlConfig

        config = EtlConfig()
        with psycopg2.connect(config.pg_dsn()) as conn, conn.cursor() as cur:
            cur.execute(
                """
                SELECT r.id, d.name, r.error_message
                FROM pipeline_runs r
                LEFT JOIN datasets d ON d.id = r.dataset_id
                WHERE r.status = 'failed'
                  AND r.started_at >= now() - interval '24 hours'
                ORDER BY r.started_at DESC
                """
            )
            failed_runs = [
                {"run_id": str(row[0]), "dataset": row[1], "error": (row[2] or "")[:200]}
                for row in cur.fetchall()
            ]

            cur.execute(
                """
                SELECT DISTINCT ON (q.dataset_id) d.name, q.score
                FROM data_quality_reports q
                JOIN datasets d ON d.id = q.dataset_id
                ORDER BY q.dataset_id, q.created_at DESC
                """
            )
            low_quality = [
                {"dataset": row[0], "score": row[1]}
                for row in cur.fetchall()
                if row[1] < SCORE_THRESHOLD
            ]

        summary = {"failed_runs": failed_runs, "low_quality_datasets": low_quality}
        logger.info("quality monitor summary: %s", json.dumps(summary))
        return summary

    @task
    def alert_if_needed(summary: dict) -> str:
        if not summary["failed_runs"] and not summary["low_quality_datasets"]:
            return "healthy"

        webhook_url = os.environ.get("ALERT_WEBHOOK_URL", "").strip()
        text = (
            f"DataFlow quality monitor: {len(summary['failed_runs'])} failed run(s), "
            f"{len(summary['low_quality_datasets'])} dataset(s) below score {SCORE_THRESHOLD}"
        )
        logger.warning(text)
        if webhook_url:
            payload = {"event": "quality.monitor.issues", "text": text, **summary}
            try:
                request = urllib.request.Request(
                    webhook_url,
                    data=json.dumps(payload).encode(),
                    headers={"Content-Type": "application/json"},
                )
                with urllib.request.urlopen(request, timeout=10) as response:
                    logger.info("quality alert delivered (%s)", response.status)
            except Exception:
                logger.warning("quality alert could not be delivered", exc_info=True)
        return "issues-found"

    alert_if_needed(collect_issues())


data_quality_monitor()
