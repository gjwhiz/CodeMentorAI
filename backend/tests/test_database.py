from pathlib import Path

from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import create_engine, text

from codementorai.db.session import Database


def test_session_connects_to_postgresql(database):
    settings = database[0]
    database = Database(settings)
    try:
        with database.session() as session:
            name, version = session.execute(
                text("SELECT current_database(), current_setting('server_version_num')")
            ).one()
            assert name == settings.postgres_db
            assert int(version) >= 170000
    finally:
        database.close()


def test_live_database_is_at_the_alembic_head(database):
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    expected = ScriptDirectory.from_config(config).get_heads()
    assert len(expected) == 1

    engine = create_engine(database[0].migration_database_url, hide_parameters=True)
    try:
        with engine.connect() as connection:
            assert MigrationContext.configure(connection).get_current_heads() == tuple(expected)
    finally:
        engine.dispose()
