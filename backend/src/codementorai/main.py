import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from codementorai.api.errors import register_error_handlers
from codementorai.api.v1.health import router as health_router
from codementorai.config import Settings
from codementorai.db.session import Database
from codementorai.logging_config import configure_logging

logger = logging.getLogger(__name__)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings if settings is not None else Settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        configure_logging(settings.log_level)
        database = Database(settings)
        app.state.database = database
        try:
            logger.info("application_started")
            yield
        finally:
            database.close()
            logger.info("application_stopped")

    app = FastAPI(title="CodeMentorAI API", version="0.1.0", lifespan=lifespan)
    register_error_handlers(app)
    app.include_router(health_router, prefix="/api/v1")
    return app
