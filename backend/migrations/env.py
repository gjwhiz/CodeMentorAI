from alembic import context
from sqlalchemy import create_engine
from sqlalchemy.pool import NullPool

from codementorai.assignments.models import Assignment
from codementorai.classrooms import models  # noqa: F401
from codementorai.config import Settings
from codementorai.submissions import models as submission_models  # noqa: F401
from codementorai.diagnostics import models as diagnostic_models  # noqa: F401


def run_migrations_offline(settings: Settings) -> None:
    context.configure(
        url=settings.migration_database_url,
        target_metadata=Assignment.metadata,
        literal_binds=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online(settings: Settings) -> None:
    engine = create_engine(
        settings.migration_database_url,
        poolclass=NullPool,
        hide_parameters=True,
        connect_args={"connect_timeout": 2},
    )
    try:
        with engine.connect() as connection:
            context.configure(connection=connection, target_metadata=Assignment.metadata)
            with context.begin_transaction():
                context.run_migrations()
    finally:
        engine.dispose()


settings = context.config.attributes.get("settings") or Settings()
if context.is_offline_mode():
    run_migrations_offline(settings)
else:
    run_migrations_online(settings)
