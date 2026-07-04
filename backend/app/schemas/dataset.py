import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.dataset import DatasetStatus, SourceFormat, SourceType


class DatasetCreate(BaseModel):
    """Metadata sent alongside the multipart file upload."""

    name: str = Field(min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=2000)


class ApiIngestRequest(BaseModel):
    """Trigger a pull from a simulated external API source."""

    source: str = Field(min_length=1, max_length=64)
    records: int | None = Field(default=None, ge=1, le=20_000)
    name: str | None = Field(default=None, min_length=1, max_length=255)


class SampleSourceRead(BaseModel):
    id: str
    name: str
    description: str
    default_records: int


class DatasetUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=255)
    description: str | None = Field(default=None, max_length=2000)


class DatasetRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    description: str | None
    owner_id: uuid.UUID | None
    owner_email: str | None = None
    source_format: SourceFormat
    source_type: SourceType
    object_key: str
    size_bytes: int
    row_count: int | None
    status: DatasetStatus
    created_at: datetime
    updated_at: datetime
