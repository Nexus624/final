from typing import Annotated

from fastapi import APIRouter, Depends

from app.core.config import Settings, get_settings
from app.schemas.health import HealthResponse
from app.services.health_service import build_health

router = APIRouter(tags=["System"])


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Service health check",
    description="Reports API liveness, version, environment and the status of each dependency.",
)
def health(settings: Annotated[Settings, Depends(get_settings)]) -> HealthResponse:
    return build_health(settings)
