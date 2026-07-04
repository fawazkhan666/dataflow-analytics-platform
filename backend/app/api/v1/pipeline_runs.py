import uuid

from fastapi import APIRouter, Depends, Query

from app.api.deps import get_pipeline_run_repo, require_any_role
from app.models.pipeline_run import PipelineRun, RunStatus
from app.models.user import User
from app.repositories.pipeline_run import PipelineRunRepository
from app.schemas.common import Page
from app.schemas.pipeline_run import PipelineRunRead
from app.services.exceptions import NotFoundError

router = APIRouter(prefix="/pipeline-runs", tags=["pipeline-runs"])


def _to_read(run: PipelineRun) -> PipelineRunRead:
    read = PipelineRunRead.model_validate(run)
    read.dataset_name = run.dataset.name if run.dataset else None
    return read


@router.get("", response_model=Page[PipelineRunRead])
async def list_runs(
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    status_filter: RunStatus | None = Query(None, alias="status"),
    dataset_id: uuid.UUID | None = Query(None),
    repo: PipelineRunRepository = Depends(get_pipeline_run_repo),
    _: User = Depends(require_any_role),
) -> Page[PipelineRunRead]:
    items, total = await repo.list(
        offset=(page - 1) * page_size,
        limit=page_size,
        status=status_filter,
        dataset_id=dataset_id,
    )
    return Page(
        items=[_to_read(r) for r in items],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/{run_id}", response_model=PipelineRunRead)
async def get_run(
    run_id: uuid.UUID,
    repo: PipelineRunRepository = Depends(get_pipeline_run_repo),
    _: User = Depends(require_any_role),
) -> PipelineRunRead:
    run = await repo.get(run_id)
    if run is None:
        raise NotFoundError("Pipeline run not found")
    return _to_read(run)
