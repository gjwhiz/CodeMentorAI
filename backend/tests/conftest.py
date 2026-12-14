from pathlib import Path
from secrets import token_hex, token_urlsafe

import psycopg
import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from psycopg import sql
from pydantic import SecretStr
from sqlalchemy import create_engine, text

from codementorai import cli
from codementorai.config import Settings
from codementorai.main import create_app

ORIGIN = "http://127.0.0.1:8000"


def migration_settings(settings):
    config = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    config.attributes["settings"] = settings
    return config


@pytest.fixture(scope="module")
def disposable_database():
    local = Settings()
    suffix = token_hex(5)
    name = "codementor_test_" + suffix
    role = name + "_runtime"
    settings = local.model_copy(update={
        "postgres_db": name,
        "postgres_runtime_user": role,
        "postgres_runtime_password": SecretStr(token_hex(24)),
        "auth_jwt_secret": SecretStr(token_urlsafe(48)),
        "auth_origin": ORIGIN,
        "auth_cookie_secure": False,
    })
    with psycopg.connect(
        host=local.postgres_host, port=local.postgres_port, dbname=local.postgres_db,
        user=local.postgres_user, password=local.postgres_password.get_secret_value(), autocommit=True,
    ) as connection:
        connection.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
        try:
            command.upgrade(migration_settings(settings), "head")
            cli.configure_local_runtime(settings)
            yield settings
        finally:
            connection.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(name)))
            connection.execute(sql.SQL("DROP ROLE IF EXISTS {}").format(sql.Identifier(role)))


@pytest.fixture
def database(disposable_database):
    engine = create_engine(disposable_database.migration_database_url)
    try:
        with engine.begin() as connection:
            connection.execute(text(
                "TRUNCATE submission_diagnoses, submission_test_results, grading_jobs, submissions, assignment_concepts, concept_tags, reference_solutions, assignment_test_cases, "
                "assignment_versions, assignments, auth_audit_events, classroom_join_codes, classroom_memberships, classrooms, "
                "refresh_tokens, refresh_sessions, users, auth_login_limits"
            ))
        yield disposable_database, engine
    finally:
        engine.dispose()


@pytest.fixture
def api(database):
    settings, _ = database
    with TestClient(create_app(settings), base_url=ORIGIN) as client:
        yield client


@pytest.fixture
def alembic_config(database):
    return migration_settings(database[0])
