"""Platform-wide data-quality endpoints (per-dataset reports live under
/datasets/{id}/quality)."""
from fastapi import APIRouter, Depends

from app.api.deps import get_quality_service, require_any_role
from app.services.quality import QualityService

router = APIRouter(
    prefix="/quality", tags=["quality"], dependencies=[Depends(require_any_role)]
)


@router.get("/overview")
async def quality_overview(
    service: QualityService = Depends(get_quality_service),
) -> list[dict]:
    """Latest quality score and pass/warning/failed status for every dataset."""
    return await service.overview()
