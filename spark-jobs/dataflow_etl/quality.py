"""Data-quality framework: per-column stats, a 0-100 score, and report storage.

Score = weighted blend of three ratios:
  completeness (50%) — 1 - average null ratio across columns
  uniqueness   (25%) — 1 - share of rows removed as duplicates
  validity     (25%) — 1 - share of rows rejected by validation
"""
import json
import logging
import uuid

import psycopg2
from pyspark.sql import DataFrame
from pyspark.sql import functions as F

from dataflow_etl.config import EtlConfig

logger = logging.getLogger(__name__)

WEIGHT_COMPLETENESS = 0.50
WEIGHT_UNIQUENESS = 0.25
WEIGHT_VALIDITY = 0.25


def collect_column_stats(df: DataFrame) -> list[dict]:
    """Null count/ratio and dtype per column, in a single aggregation pass."""
    total = df.count()
    if total == 0 or not df.columns:
        return []
    null_counts = df.select(
        [
            F.sum(F.col(c).isNull().cast("int")).alias(c)
            for c in df.columns
        ]
    ).first()
    dtypes = dict(df.dtypes)
    return [
        {
            "name": c,
            "dtype": dtypes[c],
            "null_count": int(null_counts[c] or 0),
            "null_ratio": round((null_counts[c] or 0) / total, 4),
        }
        for c in df.columns
    ]


def compute_score(
    total_rows: int,
    duplicate_rows: int,
    rejected_rows: int,
    column_stats: list[dict],
) -> int:
    """0-100 quality score. Pure function — unit-testable without Spark."""
    if total_rows <= 0:
        return 0

    if column_stats:
        avg_null_ratio = sum(s["null_ratio"] for s in column_stats) / len(column_stats)
    else:
        avg_null_ratio = 0.0
    completeness = 1.0 - min(1.0, avg_null_ratio)
    uniqueness = 1.0 - min(1.0, duplicate_rows / total_rows)
    validity = 1.0 - min(1.0, rejected_rows / total_rows)

    score = 100 * (
        WEIGHT_COMPLETENESS * completeness
        + WEIGHT_UNIQUENESS * uniqueness
        + WEIGHT_VALIDITY * validity
    )
    return max(0, min(100, round(score)))


def save_report(
    config: EtlConfig,
    dataset_id: str,
    run_id: str,
    score: int,
    total_rows: int,
    empty_rows: int,
    duplicate_rows: int,
    rejected_rows: int,
    column_stats: list[dict],
) -> None:
    with psycopg2.connect(config.pg_dsn()) as conn, conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO data_quality_reports
                (id, dataset_id, run_id, score, total_rows, empty_rows,
                 duplicate_rows, rejected_rows, column_stats)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            """,
            (
                str(uuid.uuid4()),
                dataset_id,
                run_id,
                score,
                total_rows,
                empty_rows,
                duplicate_rows,
                rejected_rows,
                json.dumps(column_stats),
            ),
        )
    logger.info("quality report saved: dataset=%s score=%s", dataset_id, score)
