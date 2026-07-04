import uuid
from datetime import UTC, datetime

from app.core.logging import get_logger
from app.models.dataset import Dataset, DatasetStatus, SourceFormat, SourceType
from app.models.user import User
from app.repositories.dataset import DatasetRepository
from app.schemas.dataset import DatasetCreate, DatasetUpdate
from app.services.exceptions import NotFoundError, ValidationError
from app.services.storage import StorageService

logger = get_logger(__name__)

_EXTENSION_TO_FORMAT = {
    "csv": SourceFormat.CSV,
    "json": SourceFormat.JSON,
    "xlsx": SourceFormat.XLSX,
    "xls": SourceFormat.XLSX,
}
_CONTENT_TYPES = {
    SourceFormat.CSV: "text/csv",
    SourceFormat.JSON: "application/json",
    SourceFormat.XLSX: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
}
MAX_UPLOAD_BYTES = 200 * 1024 * 1024  # 200 MB


class DatasetService:
    def __init__(self, datasets: DatasetRepository, storage: StorageService):
        self.datasets = datasets
        self.storage = storage

    async def upload(
        self,
        payload: DatasetCreate,
        filename: str,
        content: bytes,
        owner: User,
        source_type: SourceType = SourceType.UPLOAD,
    ) -> Dataset:
        if not content:
            raise ValidationError("Uploaded file is empty")
        if len(content) > MAX_UPLOAD_BYTES:
            raise ValidationError("File exceeds the 200 MB upload limit")

        extension = filename.rsplit(".", 1)[-1].lower() if "." in filename else ""
        source_format = _EXTENSION_TO_FORMAT.get(extension)
        if source_format is None:
            raise ValidationError(
                "Unsupported file type. Supported formats: CSV, JSON, XLSX"
            )

        dataset_id = uuid.uuid4()
        # Raw-zone layout: raw/<yyyy>/<mm>/<dd>/<dataset-id>/<original filename>.
        # Originals are immutable — the ETL only ever reads from this key.
        now = datetime.now(UTC)
        object_key = f"raw/{now:%Y/%m/%d}/{dataset_id}/{filename}"
        self.storage.upload_raw(
            object_key, content, content_type=_CONTENT_TYPES[source_format]
        )

        dataset = Dataset(
            id=dataset_id,
            name=payload.name,
            description=payload.description,
            owner_id=owner.id,
            source_format=source_format,
            source_type=source_type,
            object_key=object_key,
            size_bytes=len(content),
            status=DatasetStatus.UPLOADED,
        )
        dataset = await self.datasets.add(dataset)
        logger.info(
            "dataset_uploaded",
            dataset_id=str(dataset.id),
            name=dataset.name,
            size_bytes=dataset.size_bytes,
            owner=owner.email,
        )
        return dataset

    async def get(self, dataset_id: uuid.UUID) -> Dataset:
        dataset = await self.datasets.get(dataset_id)
        if dataset is None:
            raise NotFoundError("Dataset not found")
        return dataset

    async def list(
        self,
        page: int,
        page_size: int,
        status: DatasetStatus | None = None,
        search: str | None = None,
    ) -> tuple[list[Dataset], int]:
        return await self.datasets.list(
            offset=(page - 1) * page_size,
            limit=page_size,
            status=status,
            search=search,
        )

    async def update(self, dataset_id: uuid.UUID, payload: DatasetUpdate) -> Dataset:
        dataset = await self.get(dataset_id)
        if payload.name is not None:
            dataset.name = payload.name
        if payload.description is not None:
            dataset.description = payload.description
        return await self.datasets.save(dataset)

    async def delete(self, dataset_id: uuid.UUID) -> None:
        dataset = await self.get(dataset_id)
        try:
            self.storage.delete_raw(dataset.object_key)
        except Exception:
            logger.warning(
                "raw_object_delete_failed", object_key=dataset.object_key
            )
        await self.datasets.delete(dataset)

    async def download_url(self, dataset_id: uuid.UUID) -> str:
        dataset = await self.get(dataset_id)
        return self.storage.presigned_download_url(dataset.object_key)
