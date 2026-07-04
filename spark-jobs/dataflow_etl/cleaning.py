"""PySpark cleaning/validation transformations.

All functions are pure (DataFrame in, DataFrame out) so they are unit-testable
with a local SparkSession and reusable across datasets.
"""
import re

from pyspark.sql import DataFrame
from pyspark.sql import functions as F
from pyspark.sql import types as T

# Columns a dataset must expose (after normalization) to flow into the
# sales star schema. Extra columns are allowed and ignored.
SALES_REQUIRED_COLUMNS = {
    "order_id",
    "order_date",
    "product_id",
    "product_name",
    "customer_id",
    "customer_name",
    "quantity",
    "unit_price",
}
SALES_OPTIONAL_COLUMNS = {"category", "email", "country", "segment"}


def normalize_column_names(df: DataFrame) -> DataFrame:
    """lowercase, trim, and snake_case all column names."""
    renamed = df
    for col in df.columns:
        clean = re.sub(r"[^0-9a-zA-Z]+", "_", col.strip()).strip("_").lower()
        if clean != col:
            renamed = renamed.withColumnRenamed(col, clean)
    return renamed


def trim_string_columns(df: DataFrame) -> DataFrame:
    for field in df.schema.fields:
        if isinstance(field.dataType, T.StringType):
            df = df.withColumn(field.name, F.trim(F.col(field.name)))
    return df


def drop_empty_rows(df: DataFrame) -> DataFrame:
    """Drop rows where every column is null (common with trailing CSV lines)."""
    return df.dropna(how="all")


def deduplicate(df: DataFrame) -> DataFrame:
    return df.dropDuplicates()


def clean(df: DataFrame) -> DataFrame:
    """Standard cleaning applied to every ingested dataset."""
    return deduplicate(drop_empty_rows(trim_string_columns(normalize_column_names(df))))


def is_sales_schema(df: DataFrame) -> bool:
    return SALES_REQUIRED_COLUMNS.issubset(set(df.columns))


def cast_sales_types(df: DataFrame) -> DataFrame:
    """Cast the sales contract columns to their canonical types."""
    df = (
        df.withColumn("order_id", F.col("order_id").cast(T.StringType()))
        .withColumn("order_date", F.to_date(F.col("order_date")))
        .withColumn("product_id", F.col("product_id").cast(T.StringType()))
        .withColumn("customer_id", F.col("customer_id").cast(T.StringType()))
        .withColumn("quantity", F.col("quantity").cast(T.IntegerType()))
        .withColumn("unit_price", F.col("unit_price").cast(T.DoubleType()))
    )
    for optional in SALES_OPTIONAL_COLUMNS:
        if optional not in df.columns:
            df = df.withColumn(optional, F.lit(None).cast(T.StringType()))
    return df.withColumn(
        "total_amount", F.round(F.col("quantity") * F.col("unit_price"), 2)
    )


def split_valid_sales(df: DataFrame) -> tuple[DataFrame, DataFrame]:
    """Split into (valid, rejected). A row is rejected when a required field is
    null after casting (bad type or missing) or quantity/price are non-positive."""
    validity = (
        F.col("order_id").isNotNull()
        & F.col("order_date").isNotNull()
        & F.col("product_id").isNotNull()
        & F.col("customer_id").isNotNull()
        & F.col("quantity").isNotNull()
        & (F.col("quantity") > 0)
        & F.col("unit_price").isNotNull()
        & (F.col("unit_price") > 0)
    )
    return df.filter(validity), df.filter(~validity)
