import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from codementorai.api.errors import register_error_handlers
from codementorai.api.middleware import RequestMiddleware
from codementorai.api.v1.admin import router as admin_router
from codementorai.api.v1.analytics import router as analytics_router
from codementorai.api.v1.assignments import router as assignment_router
from codementorai.api.v1.auth import router as auth_router
from codementorai.api.v1.classrooms import router as classroom_router
from codementorai.api.v1.diagnostics import router as diagnostic_router
from codementorai.api.v1.health import router as health_router
from codementorai.api.v1.submissions import router as submission_router
from codementorai.auth.security import dummy_hash
from codementorai.config import Settings
from codementorai.db.session import Database
from codementorai.logging_config import configure_logging

logger = logging.getLogger(__name__)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings if settings is not None else Settings()

    database_url = settings.database_url

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        configure_logging(settings.log_level)
        if settings.auth_jwt_secret is not None:
            dummy_hash()
        database = Database(database_url)
        app.state.database = database
        app.state.settings = settings
        try:
            logger.info("application_started")
            yield
        finally:
            database.close()
            logger.info("application_stopped")

    app = FastAPI(title="CodeMentorAI API", version="0.1.0", lifespan=lifespan)
    register_error_handlers(app)
    app.add_middleware(RequestMiddleware, max_body_bytes=settings.max_request_body_bytes)
    app.include_router(health_router, prefix="/api/v1")
    app.include_router(auth_router, prefix="/api/v1")
    app.include_router(admin_router, prefix="/api/v1")
    app.include_router(analytics_router, prefix="/api/v1")
    app.include_router(classroom_router, prefix="/api/v1")
    app.include_router(assignment_router, prefix="/api/v1")
    app.include_router(submission_router, prefix="/api/v1")
    app.include_router(diagnostic_router, prefix="/api/v1")
    return app
