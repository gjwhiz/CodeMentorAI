from alembic import context
from sqlalchemy import create_engine
from sqlalchemy.pool import NullPool

from codementorai.config import Settings
from codementorai.db.base import Base


def run_migrations_offline(settings: Settings) -> None:
    context.configure(
        url=settings.database_url,
        target_metadata=Base.metadata,
        literal_binds=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online(settings: Settings) -> None:
    engine = create_engine(
        settings.database_url,
        poolclass=NullPool,
        hide_parameters=True,
        connect_args={"connect_timeout": 2},
    )
    try:
        with engine.connect() as connection:
            context.configure(connection=connection, target_metadata=Base.metadata)
            with context.begin_transaction():
                context.run_migrations()
    finally:
        engine.dispose()


settings = Settings()
if context.is_offline_mode():
    run_migrations_offline(settings)
else:
    run_migrations_online(settings)
