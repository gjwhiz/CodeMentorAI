from typing import Literal

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from codementorai.api.errors import DatabaseUnavailable, ErrorResponse
from codementorai.db.session import Database

router = APIRouter(tags=["Health"])


class HealthResponse(BaseModel):
    status: Literal["ok", "ready"]


@router.get("/health")
def health(response: Response) -> HealthResponse:
    response.headers["Cache-Control"] = "no-store"
    return HealthResponse(status="ok")


@router.get("/ready", responses={503: {"model": ErrorResponse}})
def ready(request: Request, response: Response) -> HealthResponse:
    database: Database = request.app.state.database
    try:
        with database.session() as session:
            session.execute(text("SELECT 1")).scalar_one()
    except SQLAlchemyError:
        raise DatabaseUnavailable from None

    response.headers["Cache-Control"] = "no-store"
    return HealthResponse(status="ready")
