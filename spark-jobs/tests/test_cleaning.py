"""Unit tests for the PySpark cleaning transformations (local Spark session)."""
import pytest
from pyspark.sql import SparkSession

from dataflow_etl import cleaning


@pytest.fixture(scope="session")
def spark():
    session = (
        SparkSession.builder.master("local[1]")
        .appName("dataflow-etl-tests")
        .config("spark.ui.enabled", "false")
        .config("spark.sql.shuffle.partitions", "2")
        .getOrCreate()
    )
    yield session
    session.stop()


def test_normalize_column_names(spark):
    df = spark.createDataFrame([("a", "b")], ["Order ID", "  Unit-Price "])
    result = cleaning.normalize_column_names(df)
    assert result.columns == ["order_id", "unit_price"]


def test_clean_removes_duplicates_and_empty_rows(spark):
    df = spark.createDataFrame(
        [
            ("SO-1", "2"),
            ("SO-1", "2"),  # duplicate
            (None, None),  # fully empty
            ("SO-2", "5"),
        ],
        ["order_id", "quantity"],
    )
    result = cleaning.clean(df)
    assert result.count() == 2


def test_trim_string_columns(spark):
    df = spark.createDataFrame([("  SO-1  ",)], ["order_id"])
    result = cleaning.trim_string_columns(df)
    assert result.first()["order_id"] == "SO-1"


def _sales_df(spark, rows):
    columns = [
        "order_id", "order_date", "product_id", "product_name",
        "customer_id", "customer_name", "quantity", "unit_price",
    ]
    return spark.createDataFrame(rows, columns)


def test_is_sales_schema(spark):
    sales = _sales_df(
        spark, [("SO-1", "2026-01-01", "P-1", "Desk", "C-1", "Acme", "2", "10.5")]
    )
    assert cleaning.is_sales_schema(sales)

    other = spark.createDataFrame([("x",)], ["some_column"])
    assert not cleaning.is_sales_schema(other)


def test_cast_and_split_valid_sales(spark):
    df = _sales_df(
        spark,
        [
            ("SO-1", "2026-01-05", "P-1", "Desk", "C-1", "Acme", "2", "10.50"),
            ("SO-2", "2026-02-30", "P-1", "Desk", "C-1", "Acme", "2", "10.50"),  # bad date
            ("SO-3", "2026-01-06", "P-2", "Chair", "C-2", "Borealis", "-1", "5.00"),  # neg qty
            ("SO-4", "2026-01-07", "P-2", "Chair", "C-2", "Borealis", "abc", "5.00"),  # bad qty
        ],
    )
    typed = cleaning.cast_sales_types(df)
    valid, rejected = cleaning.split_valid_sales(typed)

    assert valid.count() == 1
    assert rejected.count() == 3

    row = valid.first()
    assert row["quantity"] == 2
    assert row["total_amount"] == 21.0
    # optional columns are added as nulls so downstream schema is stable
    assert "category" in typed.columns
