from datetime import date

from pydantic import BaseModel


class DashboardStats(BaseModel):
    total_datasets: int
    datasets_ready: int
    total_runs: int
    runs_succeeded: int
    runs_failed: int
    rows_processed_total: int
    storage_bytes: int


class RunsByDay(BaseModel):
    day: date
    success: int
    failed: int


class RowsByDay(BaseModel):
    day: date
    rows: int


class RecentRun(BaseModel):
    id: str
    dag_id: str
    dataset_name: str | None
    status: str
    started_at: str
    rows_processed: int


class WarehouseSummary(BaseModel):
    fact_rows: int
    revenue_by_category: list[dict]
    revenue_by_day: list[dict]
