import uuid

from fastapi import APIRouter, Depends, File, Form, Query, UploadFile, status

from app.api.deps import (
    get_audit_service,
    get_dataset_service,
    get_quality_service,
    require_admin,
    require_any_role,
)
from app.models.dataset import Dataset, DatasetStatus, SourceType
from app.models.user import User
from app.schemas.common import Page
from app.schemas.dataset import (
    ApiIngestRequest,
    DatasetCreate,
    DatasetRead,
    DatasetUpdate,
    SampleSourceRead,
)
from app.schemas.quality import LineageGraph, QualityReportRead
from app.services.audit import AuditService
from app.services.dataset import DatasetService
from app.services.quality import QualityService
from app.services.sample_sources import SAMPLE_SOURCES, pull_from_source

router = APIRouter(prefix="/datasets", tags=["datasets"])


def _to_read(dataset: Dataset) -> DatasetRead:
    read = DatasetRead.model_validate(dataset)
    read.owner_email = dataset.owner.email if dataset.owner else None
    return read


@router.get("", response_model=Page[DatasetRead])
async def list_datasets(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status_filter: DatasetStatus | None = Query(None, alias="status"),
    search: str | None = Query(None, max_length=255),
    service: DatasetService = Depends(get_dataset_service),
    _: User = Depends(require_any_role),
) -> Page[DatasetRead]:
    items, total = await service.list(page, page_size, status_filter, search)
    return Page(
        items=[_to_read(d) for d in items], total=total, page=page, page_size=page_size
    )


@router.post("", response_model=DatasetRead, status_code=status.HTTP_201_CREATED)
async def upload_dataset(
    name: str = Form(..., min_length=1, max_length=255),
    description: str | None = Form(None, max_length=2000),
    file: UploadFile = File(...),
    service: DatasetService = Depends(get_dataset_service),
    audit: AuditService = Depends(get_audit_service),
    user: User = Depends(require_any_role),
) -> DatasetRead:
    content = await file.read()
    dataset = await service.upload(
        DatasetCreate(name=name, description=description),
        filename=file.filename or "upload.csv",
        content=content,
        owner=user,
    )
    await audit.log(
        user,
        "dataset.upload",
        "dataset",
        str(dataset.id),
        {"name": dataset.name, "size_bytes": dataset.size_bytes},
    )
    return _to_read(dataset)


# -------------------------------------------------- simulated API ingestion
# (registered before /{dataset_id} so the literal paths are not shadowed)


@router.get("/sources", response_model=list[SampleSourceRead])
async def list_ingest_sources(
    _: User = Depends(require_any_role),
) -> list[SampleSourceRead]:
    """Simulated external API sources available for ingestion."""
    return [
        SampleSourceRead.model_validate(s, from_attributes=True)
        for s in SAMPLE_SOURCES.values()
    ]


@router.post("/ingest-api", response_model=DatasetRead, status_code=status.HTTP_201_CREATED)
async def ingest_from_api(
    payload: ApiIngestRequest,
    service: DatasetService = Depends(get_dataset_service),
    audit: AuditService = Depends(get_audit_service),
    user: User = Depends(require_any_role),
) -> DatasetRead:
    """Pull a batch from a simulated API source into the raw zone + catalog."""
    filename, content = pull_from_source(payload.source, payload.records)
    source = SAMPLE_SOURCES[payload.source]
    dataset = await service.upload(
        DatasetCreate(
            name=payload.name or f"{source.name} pull",
            description=f"Ingested from simulated source: {source.description}",
        ),
        filename=filename,
        content=content,
        owner=user,
        source_type=SourceType.API,
    )
    await audit.log(
        user,
        "dataset.ingest_api",
        "dataset",
        str(dataset.id),
        {"source": payload.source, "size_bytes": dataset.size_bytes},
    )
    return _to_read(dataset)


@router.get("/{dataset_id}", response_model=DatasetRead)
async def get_dataset(
    dataset_id: uuid.UUID,
    service: DatasetService = Depends(get_dataset_service),
    _: User = Depends(require_any_role),
) -> DatasetRead:
    return _to_read(await service.get(dataset_id))


@router.patch("/{dataset_id}", response_model=DatasetRead)
async def update_dataset(
    dataset_id: uuid.UUID,
    payload: DatasetUpdate,
    service: DatasetService = Depends(get_dataset_service),
    _: User = Depends(require_any_role),
) -> DatasetRead:
    return _to_read(await service.update(dataset_id, payload))


@router.delete("/{dataset_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_dataset(
    dataset_id: uuid.UUID,
    service: DatasetService = Depends(get_dataset_service),
    audit: AuditService = Depends(get_audit_service),
    user: User = Depends(require_admin),  # deleting data is admin-only
) -> None:
    dataset = await service.get(dataset_id)
    name = dataset.name
    await service.delete(dataset_id)
    await audit.log(user, "dataset.delete", "dataset", str(dataset_id), {"name": name})


@router.get("/{dataset_id}/download-url")
async def dataset_download_url(
    dataset_id: uuid.UUID,
    service: DatasetService = Depends(get_dataset_service),
    _: User = Depends(require_any_role),
) -> dict:
    return {"url": await service.download_url(dataset_id)}


# ---------------------------------------------------------------- catalog


@router.get("/{dataset_id}/quality", response_model=QualityReportRead)
async def dataset_quality(
    dataset_id: uuid.UUID,
    service: DatasetService = Depends(get_dataset_service),
    quality: QualityService = Depends(get_quality_service),
    _: User = Depends(require_any_role),
) -> QualityReportRead:
    """Latest data-quality report (score, column stats) for the dataset."""
    await service.get(dataset_id)  # 404 if the dataset doesn't exist
    return QualityReportRead.model_validate(await quality.latest_report(dataset_id))


@router.get("/{dataset_id}/quality/history", response_model=list[QualityReportRead])
async def dataset_quality_history(
    dataset_id: uuid.UUID,
    service: DatasetService = Depends(get_dataset_service),
    quality: QualityService = Depends(get_quality_service),
    _: User = Depends(require_any_role),
) -> list[QualityReportRead]:
    await service.get(dataset_id)
    return [
        QualityReportRead.model_validate(r)
        for r in await quality.report_history(dataset_id)
    ]


@router.get("/{dataset_id}/lineage", response_model=LineageGraph)
async def dataset_lineage(
    dataset_id: uuid.UUID,
    service: DatasetService = Depends(get_dataset_service),
    quality: QualityService = Depends(get_quality_service),
    _: User = Depends(require_any_role),
) -> LineageGraph:
    """source -> staging -> warehouse lineage for the dataset."""
    dataset = await service.get(dataset_id)
    return await quality.lineage(dataset)
