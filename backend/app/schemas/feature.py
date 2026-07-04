import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

ALLOWED_DTYPES = {"numeric", "categorical", "boolean", "timestamp"}


class FeatureCreate(BaseModel):
    name: str = Field(min_length=1, max_length=255, pattern=r"^[a-z][a-z0-9_]*$")
    description: str | None = Field(default=None, max_length=2000)
    entity: str = Field(min_length=1, max_length=128)
    dtype: str = Field(pattern=r"^(numeric|categorical|boolean|timestamp)$")
    expression: str = Field(min_length=1, max_length=4000)


class FeatureRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    description: str | None
    entity: str
    dtype: str
    expression: str
    owner_email: str
    created_at: datetime
