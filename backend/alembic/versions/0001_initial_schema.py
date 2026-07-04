"""Initial schema: app tables + staging/warehouse star schema.

Revision ID: 0001
Revises:
Create Date: 2026-07-02

"""
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID

from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

user_role = sa.Enum("admin", "analyst", name="userrole")
source_format = sa.Enum("csv", "json", "xlsx", name="sourceformat")
dataset_status = sa.Enum("uploaded", "processing", "ready", "failed", name="datasetstatus")
run_status = sa.Enum("queued", "running", "success", "failed", name="runstatus")


def upgrade() -> None:
    # ------------------------------------------------------------------ app
    op.create_table(
        "users",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("email", sa.String(255), nullable=False, unique=True, index=True),
        sa.Column("full_name", sa.String(255), nullable=False),
        sa.Column("hashed_password", sa.String(255), nullable=False),
        sa.Column("role", user_role, nullable=False, server_default="analyst"),
        sa.Column("is_active", sa.Boolean(), nullable=False, server_default="true"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )

    op.create_table(
        "datasets",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(255), nullable=False, index=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column(
            "owner_id",
            UUID(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("source_format", source_format, nullable=False),
        sa.Column("object_key", sa.String(1024), nullable=False),
        sa.Column("size_bytes", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("row_count", sa.BigInteger(), nullable=True),
        sa.Column(
            "status", dataset_status, nullable=False, server_default="uploaded", index=True
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )

    op.create_table(
        "pipeline_runs",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("dag_id", sa.String(255), nullable=False, index=True),
        sa.Column(
            "dataset_id",
            UUID(as_uuid=True),
            sa.ForeignKey("datasets.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("status", run_status, nullable=False, server_default="queued", index=True),
        sa.Column(
            "triggered_by", sa.String(255), nullable=False, server_default="scheduler"
        ),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("rows_processed", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("rows_rejected", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column("error_message", sa.Text(), nullable=True),
    )

    # -------------------------------------------------- staging + warehouse
    op.execute("CREATE SCHEMA IF NOT EXISTS staging")
    op.execute("CREATE SCHEMA IF NOT EXISTS warehouse")

    op.execute(
        """
        CREATE TABLE warehouse.dim_date (
            date_key     INTEGER PRIMARY KEY,        -- yyyymmdd
            full_date    DATE NOT NULL UNIQUE,
            year         INTEGER NOT NULL,
            quarter      INTEGER NOT NULL,
            month        INTEGER NOT NULL,
            month_name   VARCHAR(16) NOT NULL,
            day          INTEGER NOT NULL,
            day_of_week  INTEGER NOT NULL,
            day_name     VARCHAR(16) NOT NULL,
            is_weekend   BOOLEAN NOT NULL
        )
        """
    )

    op.execute(
        """
        CREATE TABLE warehouse.dim_product (
            product_key  BIGSERIAL PRIMARY KEY,
            product_id   VARCHAR(64) NOT NULL UNIQUE,  -- natural key from source
            product_name VARCHAR(255) NOT NULL,
            category     VARCHAR(128) NOT NULL DEFAULT 'Uncategorized',
            unit_price   NUMERIC(12, 2),
            loaded_at    TIMESTAMPTZ NOT NULL DEFAULT now()
        )
        """
    )

    # SCD Type 2: history preserved via valid_from / valid_to / is_current
    op.execute(
        """
        CREATE TABLE warehouse.dim_customer (
            customer_key  BIGSERIAL PRIMARY KEY,
            customer_id   VARCHAR(64) NOT NULL,
            customer_name VARCHAR(255) NOT NULL,
            email         VARCHAR(255),
            country       VARCHAR(128),
            segment       VARCHAR(64),
            valid_from    TIMESTAMPTZ NOT NULL DEFAULT now(),
            valid_to      TIMESTAMPTZ,
            is_current    BOOLEAN NOT NULL DEFAULT true
        )
        """
    )
    op.execute(
        "CREATE UNIQUE INDEX uq_dim_customer_current "
        "ON warehouse.dim_customer (customer_id) WHERE is_current"
    )

    op.execute(
        """
        CREATE TABLE warehouse.fact_sales (
            sale_key     BIGSERIAL PRIMARY KEY,
            order_id     VARCHAR(64) NOT NULL,
            date_key     INTEGER NOT NULL REFERENCES warehouse.dim_date (date_key),
            product_key  BIGINT NOT NULL REFERENCES warehouse.dim_product (product_key),
            customer_key BIGINT NOT NULL REFERENCES warehouse.dim_customer (customer_key),
            quantity     INTEGER NOT NULL,
            unit_price   NUMERIC(12, 2) NOT NULL,
            total_amount NUMERIC(14, 2) NOT NULL,
            dataset_id   UUID,
            loaded_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
            CONSTRAINT uq_fact_sales_order_product UNIQUE (order_id, product_key)
        )
        """
    )
    op.execute("CREATE INDEX ix_fact_sales_date_key ON warehouse.fact_sales (date_key)")


def downgrade() -> None:
    op.execute("DROP SCHEMA IF EXISTS warehouse CASCADE")
    op.execute("DROP SCHEMA IF EXISTS staging CASCADE")
    op.drop_table("pipeline_runs")
    op.drop_table("datasets")
    op.drop_table("users")
    run_status.drop(op.get_bind(), checkfirst=True)
    dataset_status.drop(op.get_bind(), checkfirst=True)
    source_format.drop(op.get_bind(), checkfirst=True)
    user_role.drop(op.get_bind(), checkfirst=True)
