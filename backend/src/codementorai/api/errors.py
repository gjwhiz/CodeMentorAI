import logging

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from starlette.exceptions import HTTPException

from codementorai.auth.schemas import MAX_PASSWORD_LENGTH, MIN_NEW_PASSWORD_LENGTH
from codementorai.logging_config import request_log_fields

logger = logging.getLogger(__name__)


class ErrorDetail(BaseModel):
    code: str
    message: str


class ErrorResponse(BaseModel):
    error: ErrorDetail


class DatabaseUnavailable(Exception):
    def __init__(self, reason: str) -> None:
        self.reason = reason


class ApiError(Exception):
    def __init__(
        self, status_code: int, code: str, message: str, headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(code)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.headers = headers


def error_response(
    status_code: int,
    code: str,
    message: str,
    headers: dict[str, str] | None = None,
) -> JSONResponse:
    error = ErrorResponse(error=ErrorDetail(code=code, message=message))
    return JSONResponse(
        status_code=status_code,
        content=error.model_dump(),
        headers={"Cache-Control": "no-store", **(headers or {})},
    )


def no_cache(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(ApiError)
    async def application_error(request: Request, exc: ApiError):
        return error_response(exc.status_code, exc.code, exc.message, exc.headers)

    @app.exception_handler(DatabaseUnavailable)
    async def database_unavailable(request: Request, exc: DatabaseUnavailable):
        logger.warning("database_readiness_failed", extra=request_log_fields(request.scope, reason=exc.reason))
        return error_response(503, "database_unavailable", "Database is unavailable.")

    @app.exception_handler(RequestValidationError)
    async def invalid_request(request: Request, exc: RequestValidationError):
        for issue in exc.errors():
            if (issue["loc"] in (("body", "new_password"), ("body", "temporary_password"))
                    and issue["type"] in {"too_short", "too_long"}):
                return error_response(
                    422, "invalid_password_length",
                    f"Use {MIN_NEW_PASSWORD_LENGTH} to {MAX_PASSWORD_LENGTH} characters for a new password.",
                )
        return error_response(422, "invalid_request", "Request validation failed.")

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, exc: HTTPException):
        return error_response(
            exc.status_code, f"http_{exc.status_code}", "Request failed.", exc.headers
        )
