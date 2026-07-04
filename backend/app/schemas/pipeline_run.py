import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models.pipeline_run import RunStatus


class PipelineRunRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    dag_id: str
    dataset_id: uuid.UUID | None
    dataset_name: str | None = None
    status: RunStatus
    triggered_by: str
    started_at: datetime
    finished_at: datetime | None
    rows_processed: int
    rows_rejected: int
    error_message: str | None
