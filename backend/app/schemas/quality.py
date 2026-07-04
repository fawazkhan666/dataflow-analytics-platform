import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict


class ColumnStat(BaseModel):
    name: str
    dtype: str
    null_count: int
    null_ratio: float


class QualityReportRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    dataset_id: uuid.UUID
    run_id: uuid.UUID | None
    score: int
    total_rows: int
    empty_rows: int
    duplicate_rows: int
    rejected_rows: int
    column_stats: list[ColumnStat] | None
    created_at: datetime


class LineageNode(BaseModel):
    id: str
    label: str
    kind: str  # source | job | storage | table | warehouse


class LineageEdge(BaseModel):
    source: str
    target: str


class LineageGraph(BaseModel):
    nodes: list[LineageNode]
    edges: list[LineageEdge]
