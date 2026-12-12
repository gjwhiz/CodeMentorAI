from typing import Literal

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel

from codementorai.api.errors import ErrorResponse
from codementorai.db.readiness import verify_readiness

router = APIRouter(tags=["Health"])


class HealthResponse(BaseModel):
    status: Literal["ok", "ready"]


@router.get("/health")
def health(response: Response) -> HealthResponse:
    response.headers["Cache-Control"] = "no-store"
    return HealthResponse(status="ok")


@router.get("/ready", responses={503: {"model": ErrorResponse}})
def ready(request: Request, response: Response) -> HealthResponse:
    verify_readiness(request.app.state.database, request.app.state.settings)
    response.headers["Cache-Control"] = "no-store"
    return HealthResponse(status="ready")
