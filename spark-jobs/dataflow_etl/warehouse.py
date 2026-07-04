"""Star-schema loading: set-based SQL from a staging table into the warehouse.

Dimensions:
  dim_date     — insert-if-missing calendar rows
  dim_product  — upsert on natural key (Type 1)
  dim_customer — SCD Type 2: changed attributes close the current row and
                 insert a new version (valid_from/valid_to/is_current)
Facts:
  fact_sales   — line grain; idempotent insert (ON CONFLICT DO NOTHING on order/product)
  fact_orders  — order grain; aggregated from the same staging rows
                 (ON CONFLICT DO NOTHING on order_id)
"""
import logging

import psycopg2

from dataflow_etl.config import EtlConfig

logger = logging.getLogger(__name__)

def region_case_sql(col: str) -> str:
    """Country -> region rollup used to resolve dim_region keys
    (region rows are seeded by migration 0003)."""
    return f"""
    CASE
        WHEN {col} IN ('United States', 'Canada', 'Mexico', 'Brazil',
                       'Argentina', 'Chile') THEN 'Americas'
        WHEN {col} IN ('United Kingdom', 'Germany', 'France', 'Norway',
                       'Sweden', 'Netherlands', 'Spain', 'Italy',
                       'South Africa', 'United Arab Emirates') THEN 'EMEA'
        WHEN {col} IN ('Australia', 'Singapore', 'Japan', 'India',
                       'China', 'South Korea', 'New Zealand') THEN 'APAC'
        ELSE 'Other'
    END
    """


def load_star_schema(config: EtlConfig, staging_table: str, dataset_id: str) -> int:
    """Load the sales star schema from staging.<staging_table>.
    Returns the number of new fact rows inserted."""
    stg = f'staging."{staging_table}"'

    with psycopg2.connect(config.pg_dsn()) as conn, conn.cursor() as cur:
        # ---- dim_date -----------------------------------------------------
        cur.execute(
            f"""
            INSERT INTO warehouse.dim_date
                (date_key, full_date, year, quarter, month, month_name,
                 day, day_of_week, day_name, is_weekend)
            SELECT DISTINCT
                to_char(d, 'YYYYMMDD')::int,
                d,
                extract(year FROM d)::int,
                extract(quarter FROM d)::int,
                extract(month FROM d)::int,
                trim(to_char(d, 'Month')),
                extract(day FROM d)::int,
                extract(isodow FROM d)::int,
                trim(to_char(d, 'Day')),
                extract(isodow FROM d) IN (6, 7)
            FROM (SELECT DISTINCT order_date::date AS d FROM {stg}) dates
            ON CONFLICT (date_key) DO NOTHING
            """
        )

        # ---- dim_product (Type 1 upsert) -----------------------------------
        cur.execute(
            f"""
            INSERT INTO warehouse.dim_product (product_id, product_name, category, unit_price)
            SELECT DISTINCT ON (product_id)
                product_id,
                product_name,
                COALESCE(NULLIF(category, ''), 'Uncategorized'),
                unit_price::numeric
            FROM {stg}
            ORDER BY product_id
            ON CONFLICT (product_id) DO UPDATE SET
                product_name = EXCLUDED.product_name,
                category     = EXCLUDED.category,
                unit_price   = EXCLUDED.unit_price
            """
        )

        # ---- dim_customer (SCD Type 2) --------------------------------------
        # 1) Close current rows whose tracked attributes changed.
        cur.execute(
            f"""
            WITH incoming AS (
                SELECT DISTINCT ON (customer_id)
                    customer_id, customer_name, email, country, segment
                FROM {stg}
                ORDER BY customer_id
            )
            UPDATE warehouse.dim_customer c
            SET valid_to = now(), is_current = false
            FROM incoming i
            WHERE c.customer_id = i.customer_id
              AND c.is_current
              AND (
                   c.customer_name IS DISTINCT FROM i.customer_name
                OR c.email         IS DISTINCT FROM i.email
                OR c.country       IS DISTINCT FROM i.country
                OR c.segment       IS DISTINCT FROM i.segment
              )
            """
        )
        # 2) Insert new versions for new or changed customers.
        cur.execute(
            f"""
            WITH incoming AS (
                SELECT DISTINCT ON (customer_id)
                    customer_id, customer_name, email, country, segment
                FROM {stg}
                ORDER BY customer_id
            )
            INSERT INTO warehouse.dim_customer
                (customer_id, customer_name, email, country, segment)
            SELECT i.customer_id, i.customer_name, i.email, i.country, i.segment
            FROM incoming i
            LEFT JOIN warehouse.dim_customer c
              ON c.customer_id = i.customer_id AND c.is_current
            WHERE c.customer_key IS NULL
            """
        )

        # ---- fact_sales -------------------------------------------------------
        cur.execute(
            f"""
            INSERT INTO warehouse.fact_sales
                (order_id, date_key, product_key, customer_key,
                 quantity, unit_price, total_amount, dataset_id)
            SELECT
                s.order_id,
                to_char(s.order_date::date, 'YYYYMMDD')::int,
                p.product_key,
                c.customer_key,
                round(s.quantity::numeric)::int,
                s.unit_price::numeric,
                s.total_amount::numeric,
                %s::uuid
            FROM {stg} s
            JOIN warehouse.dim_product p ON p.product_id = s.product_id
            JOIN warehouse.dim_customer c
              ON c.customer_id = s.customer_id AND c.is_current
            ON CONFLICT ON CONSTRAINT uq_fact_sales_order_product DO NOTHING
            """,
            (dataset_id,),
        )
        inserted = cur.rowcount

        # ---- fact_orders (order grain, aggregated from line items) ---------
        cur.execute(
            f"""
            INSERT INTO warehouse.fact_orders
                (order_id, date_key, customer_key, region_key,
                 item_count, total_amount, dataset_id)
            SELECT
                s.order_id,
                to_char(min(s.order_date::date), 'YYYYMMDD')::int,
                min(c.customer_key),
                min(r.region_key),
                count(*)::int,
                sum(s.total_amount::numeric),
                %s::uuid
            FROM {stg} s
            JOIN warehouse.dim_customer c
              ON c.customer_id = s.customer_id AND c.is_current
            JOIN warehouse.dim_region r
              ON r.region_name = {region_case_sql('s.country')}
            GROUP BY s.order_id
            ON CONFLICT (order_id) DO NOTHING
            """,
            (dataset_id,),
        )
        order_rows = cur.rowcount

    logger.info(
        "fact_sales: %s new rows, fact_orders: %s new rows from %s",
        inserted, order_rows, staging_table,
    )
    return inserted


def refresh_reporting_views(config: EtlConfig) -> list[str]:
    """Refresh the reporting materialized views (used by the reporting DAG)."""
    views = [
        "warehouse.rpt_daily_revenue",
        "warehouse.rpt_category_revenue",
        "warehouse.rpt_region_revenue",
    ]
    with psycopg2.connect(config.pg_dsn()) as conn, conn.cursor() as cur:
        for view in views:
            cur.execute(f"REFRESH MATERIALIZED VIEW {view}")
    logger.info("refreshed reporting views: %s", ", ".join(views))
    return views
