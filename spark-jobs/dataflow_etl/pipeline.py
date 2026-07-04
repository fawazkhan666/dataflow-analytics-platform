"""End-to-end ingestion pipeline for one dataset, with run bookkeeping.

Flow: raw file (MinIO) -> Spark clean/validate -> staged parquet (MinIO)
      -> Postgres staging table -> star schema (if the sales contract matches).

Called by the Airflow DAG per pending dataset; also runnable standalone via
run_etl.py. Status/metrics are written to the app tables (datasets,
pipeline_runs) so the platform UI reflects every run.
"""
import logging
import uuid
from datetime import datetime, timezone

import psycopg2

from dataflow_etl import cleaning, quality
from dataflow_etl.alerts import send_failure_alert
from dataflow_etl.config import EtlConfig
from dataflow_etl.io import (
    build_spark,
    load_to_staging_table,
    read_raw_file,
    write_staged_parquet,
)
from dataflow_etl.warehouse import load_star_schema

logger = logging.getLogger(__name__)

DAG_ID = "dataset_ingestion"


def find_pending_datasets(config: EtlConfig) -> list[str]:
    """IDs of datasets awaiting processing (status = uploaded)."""
    with psycopg2.connect(config.pg_dsn()) as conn, conn.cursor() as cur:
        cur.execute("SELECT id FROM datasets WHERE status = 'uploaded' ORDER BY created_at")
        return [str(row[0]) for row in cur.fetchall()]


def _fetch_dataset(config: EtlConfig, dataset_id: str) -> tuple[str, str]:
    with psycopg2.connect(config.pg_dsn()) as conn, conn.cursor() as cur:
        cur.execute(
            "SELECT object_key, source_format FROM datasets WHERE id = %s", (dataset_id,)
        )
        row = cur.fetchone()
        if row is None:
            raise ValueError(f"Dataset {dataset_id} not found")
        return row[0], row[1]


def _set_dataset_status(
    config: EtlConfig, dataset_id: str, status: str, row_count: int | None = None
) -> None:
    with psycopg2.connect(config.pg_dsn()) as conn, conn.cursor() as cur:
        if row_count is not None:
            cur.execute(
                "UPDATE datasets SET status = %s, row_count = %s, updated_at = now() "
                "WHERE id = %s",
                (status, row_count, dataset_id),
            )
        else:
            cur.execute(
                "UPDATE datasets SET status = %s, updated_at = now() WHERE id = %s",
                (status, dataset_id),
            )


def _start_run(config: EtlConfig, dataset_id: str, triggered_by: str) -> str:
    run_id = str(uuid.uuid4())
    with psycopg2.connect(config.pg_dsn()) as conn, conn.cursor() as cur:
        cur.execute(
            "INSERT INTO pipeline_runs (id, dag_id, dataset_id, status, triggered_by) "
            "VALUES (%s, %s, %s, 'running', %s)",
            (run_id, DAG_ID, dataset_id, triggered_by),
        )
    return run_id


def _finish_run(
    config: EtlConfig,
    run_id: str,
    status: str,
    rows_processed: int = 0,
    rows_rejected: int = 0,
    error_message: str | None = None,
) -> None:
    with psycopg2.connect(config.pg_dsn()) as conn, conn.cursor() as cur:
        cur.execute(
            "UPDATE pipeline_runs SET status = %s, finished_at = %s, "
            "rows_processed = %s, rows_rejected = %s, error_message = %s WHERE id = %s",
            (
                status,
                datetime.now(timezone.utc),
                rows_processed,
                rows_rejected,
                error_message,
                run_id,
            ),
        )


def process_dataset(
    dataset_id: str, config: EtlConfig | None = None, triggered_by: str = "scheduler"
) -> dict:
    """Process one dataset end to end. Returns run metrics."""
    config = config or EtlConfig()
    run_id = _start_run(config, dataset_id, triggered_by)
    _set_dataset_status(config, dataset_id, "processing")
    spark = None

    try:
        object_key, source_format = _fetch_dataset(config, dataset_id)
        spark = build_spark(config, app_name=f"dataflow-etl-{dataset_id[:8]}")

        # Cleaning is applied step by step (instead of cleaning.clean) so the
        # quality report can attribute row loss to each stage.
        raw_df = read_raw_file(spark, config, object_key, source_format)
        total_rows = raw_df.count()
        trimmed = cleaning.trim_string_columns(cleaning.normalize_column_names(raw_df))
        non_empty = cleaning.drop_empty_rows(trimmed).cache()
        non_empty_rows = non_empty.count()
        empty_rows = total_rows - non_empty_rows
        cleaned = cleaning.deduplicate(non_empty).cache()
        duplicate_rows = non_empty_rows - cleaned.count()

        rows_rejected = 0
        if cleaning.is_sales_schema(cleaned):
            typed = cleaning.cast_sales_types(cleaned)
            valid, rejected = cleaning.split_valid_sales(typed)
            valid = valid.cache()
            rows_rejected = rejected.count()
            output_df = valid
        else:
            output_df = cleaned

        write_staged_parquet(output_df, config, dataset_id)
        staging_table = f"ds_{dataset_id.replace('-', '')}"
        rows_processed = load_to_staging_table(output_df, config, staging_table)

        if cleaning.is_sales_schema(cleaned):
            fact_rows = load_star_schema(config, staging_table, dataset_id)
            logger.info("star schema loaded: %s new fact rows", fact_rows)

        column_stats = quality.collect_column_stats(output_df)
        score = quality.compute_score(
            total_rows, duplicate_rows, rows_rejected, column_stats
        )
        quality.save_report(
            config,
            dataset_id,
            run_id,
            score=score,
            total_rows=total_rows,
            empty_rows=empty_rows,
            duplicate_rows=duplicate_rows,
            rejected_rows=rows_rejected,
            column_stats=column_stats,
        )

        _set_dataset_status(config, dataset_id, "ready", row_count=rows_processed)
        _finish_run(config, run_id, "success", rows_processed, rows_rejected)
        return {
            "run_id": run_id,
            "status": "success",
            "rows_processed": rows_processed,
            "rows_rejected": rows_rejected,
        }
    except Exception as exc:
        logger.exception("dataset %s failed", dataset_id)
        _set_dataset_status(config, dataset_id, "failed")
        _finish_run(config, run_id, "failed", error_message=str(exc)[:2000])
        send_failure_alert(dataset_id, run_id, str(exc))
        return {"run_id": run_id, "status": "failed", "error": str(exc)}
    finally:
        if spark is not None:
            spark.stop()
