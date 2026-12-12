import logging
import re
from uuid import uuid4

from psycopg import OperationalError as DriverOperationalError
from sqlalchemy.exc import DBAPIError, OperationalError, TimeoutError as PoolTimeout
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from codementorai.api.errors import error_response
from codementorai.logging_config import request_log_fields

logger = logging.getLogger(__name__)
UNAVAILABLE_SQLSTATES = {"28P01", "3D000", "53300", "57P01", "57P02", "57P03"}


def safe_sqlstate(exc: Exception) -> str | None:
    state = getattr(exc.orig, "sqlstate", None) if isinstance(exc, DBAPIError) else None
    return state if isinstance(state, str) and re.fullmatch(r"[A-Z0-9]{5}", state) else None


def database_is_unavailable(exc: Exception) -> bool:
    if isinstance(exc, PoolTimeout):
        return True
    if not isinstance(exc, OperationalError):
        return False
    state = safe_sqlstate(exc)
    if state is not None:
        return state.startswith("08") or state in UNAVAILABLE_SQLSTATES
    # Connection failures before PostgreSQL replies may have no SQLSTATE.
    return exc.connection_invalidated or isinstance(exc.orig, DriverOperationalError)


class RequestMiddleware:
    def __init__(self, app: ASGIApp, *, max_body_bytes: int) -> None:
        self.app = app
        self.max_body_bytes = max_body_bytes

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        request_id = uuid4().hex
        scope.setdefault("state", {})["request_id"] = request_id
        started = False

        async def send_response(message: Message) -> None:
            nonlocal started
            if message["type"] == "http.response.start":
                started = True
                headers = [(key, value) for key, value in message.get("headers", []) if key != b"x-request-id"]
                headers.append((b"x-request-id", request_id.encode("ascii")))
                message = {**message, "headers": headers}
            await send(message)

        async def reject_size() -> None:
            await error_response(413, "request_too_large", "Request body is too large.")(
                scope, receive, send_response
            )

        lengths = [value for name, value in scope["headers"] if name == b"content-length"]
        if len(lengths) > 1 or (lengths and not lengths[0].isdigit()):
            await error_response(400, "invalid_request", "Invalid request body length.")(
                scope, receive, send_response
            )
            return
        if lengths:
            digits = lengths[0].lstrip(b"0") or b"0"
            limit = str(self.max_body_bytes).encode("ascii")
            if (len(digits), digits) > (len(limit), limit):
                await reject_size()
                return

        body = bytearray()
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            chunk = message.get("body", b"")
            if len(chunk) > self.max_body_bytes - len(body):
                await reject_size()
                return
            body.extend(chunk)
            if not message.get("more_body", False):
                break

        pending_body: bytes | None = bytes(body)
        del body

        async def replay_body() -> Message:
            nonlocal pending_body
            if pending_body is None:
                return await receive()
            message = {"type": "http.request", "body": pending_body, "more_body": False}
            pending_body = None
            return message

        try:
            await self.app(scope, replay_body, send_response)
        except Exception as exc:
            unavailable = database_is_unavailable(exc)
            event = "database_request_unavailable" if unavailable else "unhandled_request_error"
            logger.error(event, extra=request_log_fields(
                scope, error_type=type(exc).__name__, sqlstate=safe_sqlstate(exc)
            ))
            if started:
                raise RuntimeError("Response interrupted") from None
            response = (
                error_response(503, "database_unavailable", "Database is unavailable.")
                if unavailable else error_response(500, "internal_error", "Unexpected server error.")
            )
            await response(scope, receive, send_response)
