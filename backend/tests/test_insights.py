"""Unit tests for the profiling/ML functions + API tests for dataset insights."""
import io

import pandas as pd
import pytest

from app.services import profiling
from app.services.exceptions import ValidationError

# ------------------------------------------------------------ unit: profiling


def sample_df() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "order_id": [f"SO-{i:04d}" for i in range(30)],
            "order_date": pd.date_range("2026-01-01", periods=30, freq="D").astype(str),
            "amount": [100.0 + i * 10 for i in range(29)] + [5000.0],  # one outlier
            "quantity": [1 + (i % 5) for i in range(30)],
            "segment": (["Enterprise", "SMB", "Startup"] * 10),
            "email": [None if i % 10 == 0 else f"user{i}@x.com" for i in range(30)],
        }
    )


def test_load_dataframe_csv_and_empty():
    csv = b"a,b\n1,2\n3,4\n"
    df = profiling.load_dataframe(csv, "csv")
    assert list(df.columns) == ["a", "b"]
    assert len(df) == 2
    with pytest.raises(ValidationError):
        profiling.load_dataframe(b"a,b\n", "csv")  # header only -> empty


def test_column_kinds():
    kinds = profiling.column_kinds(sample_df())
    assert kinds["order_id"] == "id"
    assert kinds["order_date"] == "datetime"
    assert kinds["amount"] == "numeric"
    assert kinds["segment"] == "categorical"


def test_profile_counts_missing_and_duplicates():
    df = sample_df()
    result = profiling.profile(df)
    assert result["row_count"] == 30
    assert result["column_count"] == 6
    assert result["duplicate_rows"] == 0
    email = next(c for c in result["columns"] if c["name"] == "email")
    assert email["null_count"] == 3


def test_column_statistics_shapes():
    stats = profiling.column_statistics(sample_df())
    amount = next(s for s in stats["numeric"] if s["name"] == "amount")
    assert amount["min"] == 100.0
    assert amount["max"] == 5000.0
    assert len(amount["histogram"]) > 1
    segment = next(s for s in stats["categorical"] if s["name"] == "segment")
    assert segment["unique_count"] == 3
    assert stats["datetime"][0]["span_days"] == 29


def test_correlation_matrix_finds_relationship():
    df = pd.DataFrame({"x": range(50), "y": [v * 2.0 + 1 for v in range(50)], "z": [7] * 50})
    result = profiling.correlation_matrix(df)
    assert "x" in result["columns"] and "y" in result["columns"]
    assert "z" not in result["columns"]  # constant column excluded
    assert result["strong_pairs"][0]["correlation"] == 1.0


def test_iqr_and_zscore_outliers():
    series = pd.Series([10.0] * 20 + [10_000.0])
    assert profiling.iqr_outliers(series)["count"] == 1
    assert profiling.zscore_outliers(series, threshold=3.0)["count"] in (0, 1)


def test_detect_anomalies_includes_time_series():
    result = profiling.detect_anomalies(sample_df())
    amount = next(c for c in result["columns"] if c["name"] == "amount")
    assert amount["iqr_outliers"] >= 1
    assert result["time_series"] is not None
    assert result["time_series"]["column"] == "order_date"


def test_forecast_produces_horizon_points():
    result = profiling.forecast(sample_df(), horizon=7)
    forecast_points = [p for p in result["points"] if p["kind"] == "forecast"]
    history_points = [p for p in result["points"] if p["kind"] == "history"]
    assert len(forecast_points) == 7
    assert len(history_points) == 30
    assert result["value_column"] == "amount"  # auto-detected amount-like column


def test_forecast_requires_time_axis():
    df = pd.DataFrame({"a": [1, 2, 3]})
    with pytest.raises(ValidationError):
        profiling.forecast(df)


def test_feature_importance_numeric_target():
    df = pd.DataFrame(
        {"target": range(40), "strong": [v * 3.0 for v in range(40)],
         "noise": [(-1) ** v for v in range(40)]}
    )
    result = profiling.feature_importance(df, "target")
    assert result["features"][0]["feature"] == "strong"
    assert result["features"][0]["importance"] == 1.0


def test_feature_importance_rejects_high_cardinality_target():
    df = sample_df()
    with pytest.raises(ValidationError):
        profiling.feature_importance(df, "order_id")


def test_recommendations_flag_nulls_and_negatives():
    df = pd.DataFrame(
        {
            "mostly_null": [None] * 9 + [1],
            "amount": [-5, 10, 20, 30, 40, 50, 60, 70, 80, 90],
            "ok": list(range(10)),
        }
    )
    recs = profiling.recommendations(df)
    actions = {r["action"] for r in recs}
    assert "drop_or_impute" in actions
    assert "validate_range" in actions


def test_schema_drift_detects_changes():
    previous = [
        {"name": "a", "dtype": "string", "null_count": 0, "null_ratio": 0.0},
        {"name": "gone", "dtype": "string", "null_count": 0, "null_ratio": 0.0},
    ]
    current = [
        {"name": "a", "dtype": "double", "null_count": 5, "null_ratio": 0.5},
        {"name": "new", "dtype": "string", "null_count": 0, "null_ratio": 0.0},
    ]
    drift = profiling.schema_drift(current, previous, current_rows=90, previous_rows=100)
    assert drift["has_drift"]
    assert drift["added_columns"] == ["new"]
    assert drift["removed_columns"] == ["gone"]
    assert drift["dtype_changes"][0]["column"] == "a"
    assert drift["null_ratio_shifts"][0]["column"] == "a"
    assert drift["row_count_change"]["delta"] == -10


# --------------------------------------------------------------- API: insights

SALES_CSV = (
    "order_id,order_date,amount,quantity,segment\n"
    + "\n".join(
        f"SO-{i:04d},2026-06-{(i % 28) + 1:02d},{100 + i * 3}.5,{1 + i % 4},"
        f"{['Enterprise', 'SMB', 'Startup'][i % 3]}"
        for i in range(40)
    )
    + "\n"
)


async def upload_dataset(client, headers, csv_text=SALES_CSV, name="insights test"):
    response = await client.post(
        "/api/v1/datasets",
        headers=headers,
        data={"name": name},
        files={"file": ("test.csv", io.BytesIO(csv_text.encode()), "text/csv")},
    )
    assert response.status_code == 201, response.text
    return response.json()


async def test_profile_endpoint(client, analyst_headers):
    dataset = await upload_dataset(client, analyst_headers)
    response = await client.get(
        f"/api/v1/datasets/{dataset['id']}/profile", headers=analyst_headers
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["row_count"] == 40
    assert body["name"] == "insights test"
    assert body["summary"]
    assert any(c["kind"] == "datetime" for c in body["columns"])


async def test_statistics_and_preview_endpoints(client, analyst_headers):
    dataset = await upload_dataset(client, analyst_headers)
    stats = await client.get(
        f"/api/v1/datasets/{dataset['id']}/statistics", headers=analyst_headers
    )
    assert stats.status_code == 200
    assert any(n["name"] == "amount" for n in stats.json()["numeric"])

    preview = await client.get(
        f"/api/v1/datasets/{dataset['id']}/preview?rows=5", headers=analyst_headers
    )
    assert preview.status_code == 200
    assert len(preview.json()["rows"]) == 5


async def test_ml_insights_endpoint(client, analyst_headers):
    dataset = await upload_dataset(client, analyst_headers)
    response = await client.get(
        f"/api/v1/datasets/{dataset['id']}/ml-insights?target=amount",
        headers=analyst_headers,
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["recommendations"]
    assert body["feature_importance"]["target"] == "amount"
    assert body["drift"] is None  # no quality reports yet -> no drift comparison


async def test_anomalies_and_forecast_endpoints(client, analyst_headers):
    dataset = await upload_dataset(client, analyst_headers)
    anomalies = await client.get(
        f"/api/v1/datasets/{dataset['id']}/anomalies", headers=analyst_headers
    )
    assert anomalies.status_code == 200
    assert any(c["name"] == "amount" for c in anomalies.json()["columns"])

    forecast = await client.get(
        f"/api/v1/datasets/{dataset['id']}/forecast?horizon=7", headers=analyst_headers
    )
    assert forecast.status_code == 200
    assert sum(p["kind"] == "forecast" for p in forecast.json()["points"]) == 7


async def test_profile_of_header_only_file_is_clean_422(client, analyst_headers):
    dataset = await upload_dataset(client, analyst_headers, csv_text="a,b\n", name="empty")
    response = await client.get(
        f"/api/v1/datasets/{dataset['id']}/profile", headers=analyst_headers
    )
    assert response.status_code == 422
    assert "empty" in response.json()["detail"].lower()


async def test_profile_missing_dataset_404(client, analyst_headers):
    response = await client.get(
        "/api/v1/datasets/00000000-0000-0000-0000-000000000000/profile",
        headers=analyst_headers,
    )
    assert response.status_code == 404


# ---------------------------------------------------- API: simulated sources


async def test_list_sources_and_ingest_api(client, analyst_headers):
    sources = await client.get("/api/v1/datasets/sources", headers=analyst_headers)
    assert sources.status_code == 200
    ids = {s["id"] for s in sources.json()}
    assert {"sales_api", "payments_api", "web_events_api"} <= ids

    response = await client.post(
        "/api/v1/datasets/ingest-api",
        headers=analyst_headers,
        json={"source": "web_events_api", "records": 50},
    )
    assert response.status_code == 201, response.text
    dataset = response.json()
    assert dataset["source_type"] == "api"
    assert dataset["object_key"].startswith("raw/")

    profile = await client.get(
        f"/api/v1/datasets/{dataset['id']}/profile", headers=analyst_headers
    )
    assert profile.status_code == 200
    assert profile.json()["row_count"] == 50


async def test_ingest_api_unknown_source_422(client, analyst_headers):
    response = await client.post(
        "/api/v1/datasets/ingest-api",
        headers=analyst_headers,
        json={"source": "nope"},
    )
    assert response.status_code == 422


async def test_quality_overview_empty(client, analyst_headers):
    response = await client.get("/api/v1/quality/overview", headers=analyst_headers)
    assert response.status_code == 200
    assert response.json() == []


async def test_warehouse_tables_listed(client, analyst_headers):
    response = await client.get("/api/v1/warehouse/tables", headers=analyst_headers)
    assert response.status_code == 200
    names = {t["name"] for t in response.json()}
    assert "warehouse.fact_sales" in names
    assert "warehouse.fact_orders" in names
    assert "warehouse.dim_region" in names
