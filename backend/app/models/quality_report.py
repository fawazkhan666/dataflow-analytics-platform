import uuid
from datetime import datetime

from sqlalchemy import JSON, BigInteger, DateTime, ForeignKey, Integer, Uuid, func
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class DataQualityReport(Base):
    """One report per pipeline run of a dataset (written by the ETL job)."""

    __tablename__ = "data_quality_reports"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    dataset_id: Mapped[uuid.UUID] = mapped_column(
        Uuid, ForeignKey("datasets.id", ondelete="CASCADE"), index=True
    )
    run_id: Mapped[uuid.UUID | None] = mapped_column(Uuid, nullable=True)
    score: Mapped[int] = mapped_column(Integer)  # 0-100
    total_rows: Mapped[int] = mapped_column(BigInteger, default=0)
    empty_rows: Mapped[int] = mapped_column(BigInteger, default=0)
    duplicate_rows: Mapped[int] = mapped_column(BigInteger, default=0)
    rejected_rows: Mapped[int] = mapped_column(BigInteger, default=0)
    # [{"name": "order_id", "dtype": "string", "null_count": 0, "null_ratio": 0.0}, ...]
    column_stats: Mapped[list | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )
