"""I/O helpers: Spark session, MinIO read/write, Postgres staging load.

Design note: raw files are transferred via the MinIO SDK to/from local temp
storage instead of Spark's S3A connector. That keeps the job runnable in
local[*] mode with zero Hadoop-AWS jar configuration; at real scale you would
mount the S3A connector and read s3a:// paths directly.
"""
import csv
import io as _io
import json
import logging
import tempfile
from pathlib import Path

import psycopg2
from minio import Minio
from pyspark.sql import DataFrame, SparkSession

from dataflow_etl.config import EtlConfig

logger = logging.getLogger(__name__)


def build_spark(config: EtlConfig, app_name: str = "dataflow-etl") -> SparkSession:
    return (
        SparkSession.builder.master(config.spark_master_url)
        .appName(app_name)
        .config("spark.sql.session.timeZone", "UTC")
        .config("spark.ui.enabled", "false")
        .getOrCreate()
    )


def minio_client(config: EtlConfig) -> Minio:
    endpoint = config.s3_endpoint_url.replace("http://", "").replace("https://", "")
    return Minio(
        endpoint,
        access_key=config.s3_access_key,
        secret_key=config.s3_secret_key,
        secure=config.s3_secure,
    )


def read_raw_file(
    spark: SparkSession, config: EtlConfig, object_key: str, source_format: str
) -> DataFrame:
    """Download the raw object locally and read it into a Spark DataFrame."""
    client = minio_client(config)
    suffix = Path(object_key).suffix or f".{source_format}"

    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        response = client.get_object(config.bucket_raw, object_key)
        try:
            for chunk in response.stream(1024 * 1024):
                tmp.write(chunk)
        finally:
            response.close()
            response.release_conn()
        local_path = tmp.name

    if source_format == "csv":
        return spark.read.csv(local_path, header=True, inferSchema=False)
    if source_format == "json":
        # Support both JSON-lines and a top-level array.
        text = Path(local_path).read_text(encoding="utf-8").strip()
        if text.startswith("["):
            records = json.loads(text)
            return spark.createDataFrame(
                [{k: None if v is None else str(v) for k, v in r.items()} for r in records]
            )
        return spark.read.json(local_path)
    if source_format == "xlsx":
        # Excel goes through pandas (openpyxl); Spark has no native reader.
        import pandas as pd

        pdf = pd.read_excel(local_path, dtype=str)
        return spark.createDataFrame(pdf)
    raise ValueError(f"Unsupported source format: {source_format}")


def write_staged_parquet(df: DataFrame, config: EtlConfig, dataset_id: str) -> str:
    """Write the cleaned DataFrame as parquet and upload to the staged bucket."""
    client = minio_client(config)
    prefix = f"datasets/{dataset_id}/"

    with tempfile.TemporaryDirectory() as tmpdir:
        out_dir = Path(tmpdir) / "parquet"
        df.coalesce(1).write.mode("overwrite").parquet(str(out_dir))
        for part in out_dir.glob("*.parquet"):
            client.fput_object(config.bucket_staged, prefix + part.name, str(part))
            logger.info("staged parquet uploaded: %s%s", prefix, part.name)
    return prefix


def load_to_staging_table(df: DataFrame, config: EtlConfig, table_name: str) -> int:
    """Load a (small-to-medium) cleaned DataFrame into a Postgres staging table
    via COPY. Returns the row count."""
    pdf = df.toPandas()
    row_count = len(pdf)

    columns = [f'"{c}" TEXT' for c in pdf.columns]
    buffer = _io.StringIO()
    pdf.to_csv(buffer, index=False, header=False, quoting=csv.QUOTE_MINIMAL)
    buffer.seek(0)

    with psycopg2.connect(config.pg_dsn()) as conn, conn.cursor() as cur:
        cur.execute(f'DROP TABLE IF EXISTS staging."{table_name}"')
        cur.execute(f'CREATE TABLE staging."{table_name}" ({", ".join(columns)})')
        quoted_cols = ", ".join(f'"{c}"' for c in pdf.columns)
        cur.copy_expert(
            f'COPY staging."{table_name}" ({quoted_cols}) FROM STDIN WITH (FORMAT csv)',
            buffer,
        )
    logger.info("loaded %s rows into staging.%s", row_count, table_name)
    return row_count
