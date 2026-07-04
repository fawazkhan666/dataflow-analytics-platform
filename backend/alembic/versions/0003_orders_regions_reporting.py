"""Dataset source_type, dim_region + fact_orders, reporting materialized views.

Revision ID: 0003
Revises: 0002
Create Date: 2026-07-03

"""
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import ENUM

from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # -------------------------------------------------- datasets.source_type
    op.execute("CREATE TYPE sourcetype AS ENUM ('upload', 'api')")
    op.add_column(
        "datasets",
        sa.Column(
            "source_type",
            ENUM("upload", "api", name="sourcetype", create_type=False),
            nullable=False,
            server_default="upload",
        ),
    )

    # ------------------------------------------------------------ dim_region
    op.execute(
        """
        CREATE TABLE warehouse.dim_region (
            region_key  SERIAL PRIMARY KEY,
            region_name VARCHAR(64) NOT NULL UNIQUE
        )
        """
    )
    # Seed the fixed region rollup used by the country -> region mapping.
    op.execute(
        "INSERT INTO warehouse.dim_region (region_name) "
        "VALUES ('Americas'), ('EMEA'), ('APAC'), ('Other')"
    )

    # ----------------------------------------------------------- fact_orders
    # Order-level grain (one row per order), built by aggregating the
    # line-level sales staging data during warehouse load.
    op.execute(
        """
        CREATE TABLE warehouse.fact_orders (
            order_key    BIGSERIAL PRIMARY KEY,
            order_id     VARCHAR(64) NOT NULL UNIQUE,
            date_key     INTEGER NOT NULL REFERENCES warehouse.dim_date (date_key),
            customer_key BIGINT NOT NULL REFERENCES warehouse.dim_customer (customer_key),
            region_key   INTEGER NOT NULL REFERENCES warehouse.dim_region (region_key),
            item_count   INTEGER NOT NULL,
            total_amount NUMERIC(14, 2) NOT NULL,
            dataset_id   UUID,
            loaded_at    TIMESTAMPTZ NOT NULL DEFAULT now()
        )
        """
    )
    op.execute("CREATE INDEX ix_fact_orders_date_key ON warehouse.fact_orders (date_key)")

    # ------------------------------------------------------- reporting views
    # Materialized so dashboards read pre-aggregated data; refreshed by the
    # `reporting_refresh` Airflow DAG.
    op.execute(
        """
        CREATE MATERIALIZED VIEW warehouse.rpt_daily_revenue AS
        SELECT d.full_date AS day,
               count(DISTINCT f.order_id) AS orders,
               sum(f.quantity) AS units,
               round(sum(f.total_amount)::numeric, 2) AS revenue
        FROM warehouse.fact_sales f
        JOIN warehouse.dim_date d ON d.date_key = f.date_key
        GROUP BY d.full_date
        ORDER BY d.full_date
        """
    )
    op.execute(
        """
        CREATE MATERIALIZED VIEW warehouse.rpt_category_revenue AS
        SELECT p.category,
               count(*) AS line_items,
               round(sum(f.total_amount)::numeric, 2) AS revenue
        FROM warehouse.fact_sales f
        JOIN warehouse.dim_product p ON p.product_key = f.product_key
        GROUP BY p.category
        ORDER BY revenue DESC
        """
    )
    op.execute(
        """
        CREATE MATERIALIZED VIEW warehouse.rpt_region_revenue AS
        SELECT r.region_name,
               count(*) AS orders,
               round(sum(o.total_amount)::numeric, 2) AS revenue
        FROM warehouse.fact_orders o
        JOIN warehouse.dim_region r ON r.region_key = o.region_key
        GROUP BY r.region_name
        ORDER BY revenue DESC
        """
    )
    op.execute(
        "CREATE UNIQUE INDEX ix_rpt_daily_revenue_day ON warehouse.rpt_daily_revenue (day)"
    )


def downgrade() -> None:
    op.execute("DROP MATERIALIZED VIEW IF EXISTS warehouse.rpt_region_revenue")
    op.execute("DROP MATERIALIZED VIEW IF EXISTS warehouse.rpt_category_revenue")
    op.execute("DROP MATERIALIZED VIEW IF EXISTS warehouse.rpt_daily_revenue")
    op.execute("DROP TABLE IF EXISTS warehouse.fact_orders")
    op.execute("DROP TABLE IF EXISTS warehouse.dim_region")
    op.drop_column("datasets", "source_type")
    op.execute("DROP TYPE IF EXISTS sourcetype")
