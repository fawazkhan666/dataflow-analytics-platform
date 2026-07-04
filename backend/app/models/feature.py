import uuid
from datetime import datetime

from sqlalchemy import DateTime, String, Text, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class FeatureDefinition(Base):
    """Lightweight feature-store registry: engineered features and where they
    come from (a Postgres-backed catalog, not a full Feast deployment)."""

    __tablename__ = "feature_definitions"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    name: Mapped[str] = mapped_column(String(255), unique=True, index=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    entity: Mapped[str] = mapped_column(String(128))  # e.g. customer, product, order
    dtype: Mapped[str] = mapped_column(String(64))  # numeric | categorical | boolean | timestamp
    expression: Mapped[str] = mapped_column(Text)  # SQL/pseudo-SQL defining the feature
    owner_email: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
