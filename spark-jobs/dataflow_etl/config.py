"""ETL configuration pulled from environment variables (same names as backend)."""
import os
from dataclasses import dataclass, field


@dataclass(frozen=True)
class EtlConfig:
    postgres_host: str = field(default_factory=lambda: os.environ.get("POSTGRES_HOST", "postgres"))
    postgres_port: int = field(default_factory=lambda: int(os.environ.get("POSTGRES_PORT", "5432")))
    postgres_user: str = field(default_factory=lambda: os.environ.get("POSTGRES_USER", "dataflow"))
    postgres_password: str = field(
        default_factory=lambda: os.environ.get("POSTGRES_PASSWORD", "dataflow_dev_password")
    )
    postgres_db: str = field(default_factory=lambda: os.environ.get("POSTGRES_DB", "dataflow"))

    s3_endpoint_url: str = field(
        default_factory=lambda: os.environ.get("S3_ENDPOINT_URL", "http://minio:9000")
    )
    s3_access_key: str = field(default_factory=lambda: os.environ.get("S3_ACCESS_KEY", "dataflow"))
    s3_secret_key: str = field(
        default_factory=lambda: os.environ.get("S3_SECRET_KEY", "dataflow_dev_password")
    )
    s3_secure: bool = field(
        default_factory=lambda: os.environ.get("S3_SECURE", "false").lower() == "true"
    )
    bucket_raw: str = field(
        default_factory=lambda: os.environ.get("S3_BUCKET_RAW", "dataflow-raw")
    )
    bucket_staged: str = field(
        default_factory=lambda: os.environ.get("S3_BUCKET_STAGED", "dataflow-staged")
    )

    spark_master_url: str = field(
        default_factory=lambda: os.environ.get("SPARK_MASTER_URL", "local[*]")
    )

    def pg_dsn(self) -> str:
        return (
            f"host={self.postgres_host} port={self.postgres_port} "
            f"dbname={self.postgres_db} user={self.postgres_user} "
            f"password={self.postgres_password}"
        )
