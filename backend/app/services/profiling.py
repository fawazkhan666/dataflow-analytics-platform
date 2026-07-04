"""Dataset profiling + lightweight, explainable ML over pandas DataFrames.

Every function here is pure (DataFrame in, JSON-safe dict out) so the whole
module is unit-testable without storage or a database. The service layer
(`app/services/insights.py`) is responsible for loading the DataFrame.

Methods are deliberately simple and explainable:
  anomalies / outliers — z-score and IQR fences
  forecasting          — moving average + least-squares trend
  correlations         — Pearson matrix over numeric columns
  feature importance   — |Pearson correlation| against a target column
  drift                — schema + null-ratio comparison between ingestions
"""
import io
import math
from datetime import timedelta
from typing import Any

import numpy as np
import pandas as pd

from app.services.exceptions import ValidationError

MAX_ROWS = 100_000  # cap for profiling reads; larger files are sampled head-first
MAX_PREVIEW_ROWS = 50
MAX_HISTOGRAM_BINS = 10
MAX_CATEGORICAL_VALUES = 12
MAX_CORRELATION_COLUMNS = 12

# ------------------------------------------------------------------ loading


def load_dataframe(content: bytes, source_format: str) -> pd.DataFrame:
    """Parse raw file bytes into a DataFrame (CSV / JSON array / XLSX)."""
    try:
        if source_format == "csv":
            df = pd.read_csv(io.BytesIO(content), nrows=MAX_ROWS)
        elif source_format == "json":
            df = pd.read_json(io.BytesIO(content))
            df = df.head(MAX_ROWS)
        elif source_format == "xlsx":
            df = pd.read_excel(io.BytesIO(content), nrows=MAX_ROWS)
        else:
            raise ValidationError(f"Unsupported format for profiling: {source_format}")
    except ValidationError:
        raise
    except Exception as exc:
        raise ValidationError(f"Could not parse the dataset file: {exc}") from exc
    if df.empty or not len(df.columns):
        raise ValidationError("The dataset is empty — nothing to profile")
    df.columns = [str(c).strip().lower().replace(" ", "_") for c in df.columns]
    return df


# ------------------------------------------------------- column classification


def _is_datetime_like(series: pd.Series) -> bool:
    if pd.api.types.is_datetime64_any_dtype(series):
        return True
    if not pd.api.types.is_object_dtype(series):
        return False
    sample = series.dropna().astype(str).head(200)
    if sample.empty:
        return False
    parsed = pd.to_datetime(sample, errors="coerce", format="mixed")
    return parsed.notna().mean() >= 0.9


def column_kind(series: pd.Series) -> str:
    """numeric | datetime | boolean | categorical | text | id"""
    if pd.api.types.is_bool_dtype(series):
        return "boolean"
    if pd.api.types.is_numeric_dtype(series):
        return "numeric"
    if _is_datetime_like(series):
        return "datetime"
    non_null = series.dropna()
    if non_null.empty:
        return "text"
    unique_ratio = non_null.nunique() / len(non_null)
    if unique_ratio > 0.95 and len(non_null) > 20:
        return "id"
    if non_null.nunique() <= max(20, 0.05 * len(non_null)):
        return "categorical"
    return "text"


def column_kinds(df: pd.DataFrame) -> dict[str, str]:
    return {col: column_kind(df[col]) for col in df.columns}


def datetime_columns(df: pd.DataFrame) -> list[str]:
    return [c for c, k in column_kinds(df).items() if k == "datetime"]


def numeric_columns(df: pd.DataFrame) -> list[str]:
    return [c for c in df.columns if pd.api.types.is_numeric_dtype(df[c])]


def _to_datetime(series: pd.Series) -> pd.Series:
    if pd.api.types.is_datetime64_any_dtype(series):
        return series
    return pd.to_datetime(series, errors="coerce", format="mixed")


def _safe(value: Any) -> Any:
    """numpy/pandas scalar -> JSON-safe python value."""
    if value is None or (isinstance(value, float) and (math.isnan(value) or math.isinf(value))):
        return None
    if isinstance(value, np.integer):
        return int(value)
    if isinstance(value, np.floating):
        v = float(value)
        return None if math.isnan(v) or math.isinf(v) else round(v, 4)
    if isinstance(value, np.bool_):
        return bool(value)
    if isinstance(value, pd.Timestamp):
        return value.isoformat()
    if isinstance(value, float):
        return round(value, 4)
    return value


# ------------------------------------------------------------------ profile


def profile(df: pd.DataFrame) -> dict:
    """Dataset-level overview: shape, missing/duplicates, per-column summary."""
    kinds = column_kinds(df)
    total_cells = df.shape[0] * df.shape[1]
    missing_cells = int(df.isna().sum().sum())
    columns = []
    for col in df.columns:
        series = df[col]
        non_null = series.dropna()
        columns.append(
            {
                "name": col,
                "dtype": str(series.dtype),
                "kind": kinds[col],
                "null_count": int(series.isna().sum()),
                "null_ratio": _safe(series.isna().mean()),
                "unique_count": int(non_null.nunique()),
                "sample_values": [_safe(v) for v in non_null.unique()[:5]],
            }
        )
    return {
        "row_count": int(df.shape[0]),
        "column_count": int(df.shape[1]),
        "duplicate_rows": int(df.duplicated().sum()),
        "missing_cells": missing_cells,
        "missing_ratio": _safe(missing_cells / total_cells if total_cells else 0.0),
        "memory_bytes": int(df.memory_usage(deep=True).sum()),
        "sampled": df.shape[0] >= MAX_ROWS,
        "columns": columns,
    }


def preview(df: pd.DataFrame, rows: int = MAX_PREVIEW_ROWS) -> dict:
    """First N records, JSON-safe, for the sample-records table."""
    head = df.head(rows)
    return {
        "columns": list(head.columns),
        "rows": [[_safe(v) for v in row] for row in head.itertuples(index=False)],
        "total_rows": int(df.shape[0]),
    }


# --------------------------------------------------------------- statistics


def _histogram(series: pd.Series) -> list[dict]:
    values = series.dropna().astype(float)
    if values.empty:
        return []
    if values.nunique() == 1:
        return [{"bin_start": _safe(values.iloc[0]), "bin_end": _safe(values.iloc[0]),
                 "count": int(len(values))}]
    counts, edges = np.histogram(values, bins=min(MAX_HISTOGRAM_BINS, values.nunique()))
    return [
        {"bin_start": _safe(edges[i]), "bin_end": _safe(edges[i + 1]), "count": int(c)}
        for i, c in enumerate(counts)
    ]


def column_statistics(df: pd.DataFrame) -> dict:
    """Per-column stats: numeric distributions, categorical frequencies,
    datetime ranges. Powers the Statistics tab charts."""
    kinds = column_kinds(df)
    numeric, categorical, datetimes = [], [], []
    for col, kind in kinds.items():
        series = df[col]
        if kind == "numeric":
            desc = series.describe()
            numeric.append(
                {
                    "name": col,
                    "count": int(desc.get("count", 0)),
                    "mean": _safe(desc.get("mean")),
                    "std": _safe(desc.get("std")),
                    "min": _safe(desc.get("min")),
                    "q25": _safe(desc.get("25%")),
                    "median": _safe(desc.get("50%")),
                    "q75": _safe(desc.get("75%")),
                    "max": _safe(desc.get("max")),
                    "negative_count": int((series.dropna() < 0).sum()),
                    "zero_count": int((series.dropna() == 0).sum()),
                    "histogram": _histogram(series),
                }
            )
        elif kind in ("categorical", "boolean"):
            counts = series.astype(str).replace("nan", np.nan).dropna().value_counts()
            categorical.append(
                {
                    "name": col,
                    "unique_count": int(counts.shape[0]),
                    "top_values": [
                        {"value": str(v), "count": int(c)}
                        for v, c in counts.head(MAX_CATEGORICAL_VALUES).items()
                    ],
                }
            )
        elif kind == "datetime":
            parsed = _to_datetime(series).dropna()
            if parsed.empty:
                continue
            by_day = parsed.dt.normalize().value_counts().sort_index()
            datetimes.append(
                {
                    "name": col,
                    "min": parsed.min().isoformat(),
                    "max": parsed.max().isoformat(),
                    "span_days": int((parsed.max() - parsed.min()).days),
                    "daily_counts": [
                        {"day": day.date().isoformat(), "count": int(c)}
                        for day, c in by_day.items()
                    ],
                }
            )
    return {"numeric": numeric, "categorical": categorical, "datetime": datetimes}


# --------------------------------------------------------------- correlations


def correlation_matrix(df: pd.DataFrame) -> dict:
    cols = [
        c for c in numeric_columns(df) if df[c].dropna().nunique() > 1
    ][:MAX_CORRELATION_COLUMNS]
    if len(cols) < 2:
        return {"columns": [], "matrix": [], "strong_pairs": []}
    corr = df[cols].corr(method="pearson").round(3)
    strong = []
    for i, a in enumerate(cols):
        for b in cols[i + 1:]:
            r = corr.loc[a, b]
            if pd.notna(r) and abs(r) >= 0.5:
                strong.append({"a": a, "b": b, "correlation": _safe(r)})
    strong.sort(key=lambda p: -abs(p["correlation"]))
    matrix = [[_safe(corr.loc[a, b]) for b in cols] for a in cols]
    return {"columns": cols, "matrix": matrix, "strong_pairs": strong[:10]}


# ------------------------------------------------------- anomalies / outliers


def iqr_outliers(series: pd.Series) -> dict:
    """Tukey fences: values outside [q1 - 1.5*IQR, q3 + 1.5*IQR]."""
    values = series.dropna().astype(float)
    if len(values) < 4:
        return {"count": 0, "lower_fence": None, "upper_fence": None, "examples": []}
    q1, q3 = values.quantile(0.25), values.quantile(0.75)
    iqr = q3 - q1
    lower, upper = q1 - 1.5 * iqr, q3 + 1.5 * iqr
    outliers = values[(values < lower) | (values > upper)]
    return {
        "count": int(len(outliers)),
        "lower_fence": _safe(lower),
        "upper_fence": _safe(upper),
        "examples": [_safe(v) for v in outliers.head(5)],
    }


def zscore_outliers(series: pd.Series, threshold: float = 3.0) -> dict:
    values = series.dropna().astype(float)
    std = values.std()
    if len(values) < 4 or not std or math.isnan(std):
        return {"count": 0, "mean": _safe(values.mean() if len(values) else None), "std": None}
    z = (values - values.mean()).abs() / std
    return {
        "count": int((z > threshold).sum()),
        "mean": _safe(values.mean()),
        "std": _safe(std),
    }


def detect_anomalies(df: pd.DataFrame, threshold: float = 3.0) -> dict:
    """Per-numeric-column outliers + daily-volume anomalies on the first
    datetime column (days whose row count deviates > threshold sigma)."""
    columns = []
    for col in numeric_columns(df):
        iqr = iqr_outliers(df[col])
        z = zscore_outliers(df[col], threshold)
        columns.append(
            {
                "name": col,
                "iqr_outliers": iqr["count"],
                "zscore_outliers": z["count"],
                "lower_fence": iqr["lower_fence"],
                "upper_fence": iqr["upper_fence"],
                "mean": z["mean"],
                "std": z["std"],
                "examples": iqr["examples"],
            }
        )

    time_series = None
    date_cols = datetime_columns(df)
    if date_cols:
        parsed = _to_datetime(df[date_cols[0]]).dropna()
        by_day = parsed.dt.normalize().value_counts().sort_index()
        if len(by_day) >= 3:
            counts = by_day.astype(float)
            mean, std = counts.mean(), counts.std()
            points = []
            for day, count in counts.items():
                z = (count - mean) / std if std else 0.0
                points.append(
                    {
                        "day": day.date().isoformat(),
                        "value": int(count),
                        "zscore": _safe(z),
                        "is_anomaly": bool(std and abs(z) > threshold),
                    }
                )
            time_series = {
                "column": date_cols[0],
                "metric": "rows_per_day",
                "mean": _safe(mean),
                "std": _safe(std),
                "anomalies": sum(p["is_anomaly"] for p in points),
                "points": points,
            }
    return {"threshold": threshold, "columns": columns, "time_series": time_series}


# ------------------------------------------------------------------ forecast


def _daily_series(df: pd.DataFrame, date_col: str, value_col: str | None) -> pd.Series:
    parsed = _to_datetime(df[date_col])
    frame = pd.DataFrame({"day": parsed.dt.normalize()})
    if value_col:
        frame["value"] = pd.to_numeric(df[value_col], errors="coerce")
        series = frame.dropna().groupby("day")["value"].sum()
    else:
        series = frame.dropna().groupby("day").size().astype(float)
    return series.sort_index()


def forecast(
    df: pd.DataFrame,
    date_col: str | None = None,
    value_col: str | None = None,
    horizon: int = 14,
) -> dict:
    """Moving-average + linear-trend forecast of a daily aggregate.

    value_col given -> daily sum of that column; otherwise daily row count.
    Explainable on purpose: forecast[i] = MA(7) + trend_slope * i.
    """
    date_cols = datetime_columns(df)
    if date_col is None:
        if not date_cols:
            raise ValidationError("No date column found — forecasting needs a time axis")
        date_col = date_cols[0]
    elif date_col not in df.columns:
        raise ValidationError(f"Column '{date_col}' not found")

    if value_col is not None and value_col not in numeric_columns(df):
        raise ValidationError(f"'{value_col}' is not a numeric column")
    if value_col is None:
        # default to the most "amount-like" numeric column when present
        candidates = [c for c in numeric_columns(df)
                      if any(w in c for w in ("amount", "total", "revenue", "value", "price"))]
        value_col = candidates[0] if candidates else None

    series = _daily_series(df, date_col, value_col)
    if len(series) < 3:
        raise ValidationError("Not enough daily data points to forecast (need at least 3)")

    values = series.values.astype(float)
    window = min(7, len(values))
    moving_avg = float(np.mean(values[-window:]))
    xs = np.arange(len(values), dtype=float)
    slope = float(np.polyfit(xs, values, 1)[0])

    last_day = series.index[-1]
    points = [
        {"day": day.date().isoformat(), "value": _safe(v), "kind": "history"}
        for day, v in series.items()
    ]
    for i in range(1, horizon + 1):
        predicted = max(0.0, moving_avg + slope * i)
        points.append(
            {
                "day": (last_day + timedelta(days=i)).date().isoformat(),
                "value": _safe(predicted),
                "kind": "forecast",
            }
        )
    return {
        "metric": f"daily {value_col} (sum)" if value_col else "rows per day",
        "date_column": date_col,
        "value_column": value_col,
        "method": "moving-average + linear trend",
        "horizon": horizon,
        "points": points,
    }


# --------------------------------------------------------- feature importance


def feature_importance(df: pd.DataFrame, target: str) -> dict:
    """|Pearson r| of each numeric feature vs. the target. A categorical
    target with few classes is factorized to integer codes first."""
    if target not in df.columns:
        raise ValidationError(f"Target column '{target}' not found")
    target_series = df[target]
    if pd.api.types.is_numeric_dtype(target_series):
        encoded = target_series.astype(float)
        target_kind = "numeric"
    else:
        classes = target_series.dropna().nunique()
        if classes > 20:
            raise ValidationError(
                "Target has too many distinct values — pick a numeric or "
                "low-cardinality column"
            )
        encoded = pd.Series(pd.factorize(target_series)[0], index=target_series.index).replace(
            -1, np.nan
        )
        target_kind = "categorical"

    features = []
    for col in numeric_columns(df):
        if col == target:
            continue
        aligned = pd.concat([df[col].astype(float), encoded], axis=1).dropna()
        if len(aligned) < 4 or aligned.iloc[:, 0].nunique() < 2 or aligned.iloc[:, 1].nunique() < 2:
            continue
        r = aligned.iloc[:, 0].corr(aligned.iloc[:, 1])
        if pd.notna(r):
            features.append({"feature": col, "importance": _safe(abs(r)), "correlation": _safe(r)})
    features.sort(key=lambda f: -(f["importance"] or 0))
    if not features:
        raise ValidationError("No usable numeric features to correlate with the target")
    return {"target": target, "target_kind": target_kind, "method": "abs Pearson correlation",
            "features": features}


# ------------------------------------------------------------ recommendations


def recommendations(df: pd.DataFrame) -> list[dict]:
    """Actionable cleaning suggestions, ordered most severe first."""
    recs: list[dict] = []
    kinds = column_kinds(df)

    duplicates = int(df.duplicated().sum())
    if duplicates:
        recs.append(
            {
                "severity": "warning",
                "column": None,
                "action": "deduplicate",
                "message": f"{duplicates} exact duplicate rows "
                f"({duplicates / len(df):.1%}) — deduplicate on a stable key.",
            }
        )

    for col in df.columns:
        series = df[col]
        null_ratio = float(series.isna().mean())
        if null_ratio >= 0.5:
            recs.append(
                {
                    "severity": "critical",
                    "column": col,
                    "action": "drop_or_impute",
                    "message": f"'{col}' is {null_ratio:.0%} null — drop it or impute a default.",
                }
            )
        elif null_ratio >= 0.05:
            recs.append(
                {
                    "severity": "warning",
                    "column": col,
                    "action": "impute",
                    "message": f"'{col}' has {null_ratio:.0%} missing values — impute or "
                    "backfill from the source system.",
                }
            )
        non_null = series.dropna()
        if len(non_null) > 1 and non_null.nunique() == 1:
            recs.append(
                {
                    "severity": "info",
                    "column": col,
                    "action": "drop_constant",
                    "message": f"'{col}' is constant ('{_safe(non_null.iloc[0])}') — carries "
                    "no signal.",
                }
            )
        if kinds[col] == "numeric":
            negatives = int((non_null.astype(float) < 0).sum())
            if negatives and any(w in col for w in ("amount", "price", "quantity", "total", "qty")):
                recs.append(
                    {
                        "severity": "critical",
                        "column": col,
                        "action": "validate_range",
                        "message": f"'{col}' has {negatives} negative values — likely invalid "
                        "for a monetary/quantity field; add a validation rule.",
                    }
                )
        if kinds[col] == "datetime":
            parsed = _to_datetime(series)
            unparseable = int(parsed.isna().sum() - series.isna().sum())
            if unparseable > 0:
                recs.append(
                    {
                        "severity": "warning",
                        "column": col,
                        "action": "fix_dates",
                        "message": f"'{col}' has {unparseable} unparseable date values — "
                        "standardize to ISO 8601.",
                    }
                )

    order = {"critical": 0, "warning": 1, "info": 2}
    recs.sort(key=lambda r: order[r["severity"]])
    if not recs:
        recs.append(
            {
                "severity": "info",
                "column": None,
                "action": "none",
                "message": "No cleaning issues detected — the dataset looks healthy.",
            }
        )
    return recs


# ------------------------------------------------------------------- summary


def auto_summary(df: pd.DataFrame) -> str:
    """One-paragraph natural-language description of the dataset."""
    kinds = column_kinds(df)
    counts: dict[str, int] = {}
    for kind in kinds.values():
        counts[kind] = counts.get(kind, 0) + 1
    parts = [
        f"{df.shape[0]:,} rows × {df.shape[1]} columns "
        f"({', '.join(f'{v} {k}' for k, v in sorted(counts.items(), key=lambda i: -i[1]))})."
    ]
    missing = df.isna().mean().mean()
    duplicates = int(df.duplicated().sum())
    parts.append(
        f"Overall completeness is {1 - missing:.1%}"
        + (f" with {duplicates} duplicate rows." if duplicates else " with no duplicate rows.")
    )
    date_cols = [c for c, k in kinds.items() if k == "datetime"]
    if date_cols:
        parsed = _to_datetime(df[date_cols[0]]).dropna()
        if not parsed.empty:
            parts.append(
                f"Time axis '{date_cols[0]}' spans {parsed.min().date()} to "
                f"{parsed.max().date()}."
            )
    numerics = [c for c, k in kinds.items() if k == "numeric"]
    if numerics:
        col = numerics[0]
        values = df[col].dropna().astype(float)
        if not values.empty:
            parts.append(
                f"'{col}' ranges {values.min():,.2f}–{values.max():,.2f} "
                f"(mean {values.mean():,.2f})."
            )
    return " ".join(parts)


# --------------------------------------------------------------------- drift


def schema_drift(
    current: list[dict], previous: list[dict], current_rows: int, previous_rows: int
) -> dict:
    """Compare column stats between the two most recent ingestions.

    Input format matches data_quality_reports.column_stats:
    [{"name", "dtype", "null_count", "null_ratio"}, ...]
    """
    cur = {c["name"]: c for c in current}
    prev = {c["name"]: c for c in previous}
    added = sorted(set(cur) - set(prev))
    removed = sorted(set(prev) - set(cur))
    dtype_changes, null_shifts = [], []
    for name in set(cur) & set(prev):
        if cur[name].get("dtype") != prev[name].get("dtype"):
            dtype_changes.append(
                {"column": name, "from": prev[name].get("dtype"), "to": cur[name].get("dtype")}
            )
        delta = (cur[name].get("null_ratio") or 0) - (prev[name].get("null_ratio") or 0)
        if abs(delta) >= 0.05:
            null_shifts.append(
                {
                    "column": name,
                    "previous_null_ratio": _safe(prev[name].get("null_ratio")),
                    "current_null_ratio": _safe(cur[name].get("null_ratio")),
                    "delta": _safe(delta),
                }
            )
    row_delta = current_rows - previous_rows
    has_drift = bool(added or removed or dtype_changes or null_shifts)
    return {
        "has_drift": has_drift,
        "added_columns": added,
        "removed_columns": removed,
        "dtype_changes": dtype_changes,
        "null_ratio_shifts": null_shifts,
        "row_count_change": {
            "previous": previous_rows,
            "current": current_rows,
            "delta": row_delta,
            "delta_ratio": _safe(row_delta / previous_rows if previous_rows else None),
        },
    }
