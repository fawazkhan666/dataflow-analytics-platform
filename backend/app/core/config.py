"""Application configuration loaded from environment variables (.env)."""
from functools import lru_cache

from pydantic import computed_field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    environment: str = "dev"
    log_level: str = "INFO"

    # Postgres
    postgres_host: str = "localhost"
    postgres_port: int = 5432
    postgres_user: str = "dataflow"
    postgres_password: str = "dataflow_dev_password"
    postgres_db: str = "dataflow"

    # API / auth
    jwt_secret: str = "change-me"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60
    cors_origins: str = "http://localhost:5173"

    # Seed users (dev convenience)
    seed_demo_users: bool = True
    admin_email: str = "admin@dataflow.local"
    admin_password: str = "admin123!"
    analyst_email: str = "analyst@dataflow.local"
    analyst_password: str = "analyst123!"

    # Object storage (MinIO / S3)
    storage_backend: str = "minio"
    s3_endpoint_url: str = "http://localhost:9000"
    s3_access_key: str = "dataflow"
    s3_secret_key: str = "dataflow_dev_password"
    s3_region: str = "us-east-1"
    s3_bucket_raw: str = "dataflow-raw"
    s3_bucket_staged: str = "dataflow-staged"
    s3_secure: bool = False

    # Redis
    redis_host: str = "localhost"
    redis_port: int = 6379

    # Airflow REST API (pipeline monitoring)
    airflow_base_url: str = "http://localhost:8080"
    airflow_api_user: str = "airflow"
    airflow_api_password: str = "airflow123!"

    # Alerting: POSTed a JSON payload on pipeline failure (empty = disabled)
    alert_webhook_url: str = ""

    @computed_field
    @property
    def database_url(self) -> str:
        return (
            f"postgresql+asyncpg://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    @computed_field
    @property
    def sync_database_url(self) -> str:
        """Sync URL used by Alembic migrations."""
        return (
            f"postgresql+psycopg2://{self.postgres_user}:{self.postgres_password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
