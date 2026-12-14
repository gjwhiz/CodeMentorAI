import asyncio
import json
import sys
from importlib.metadata import version
from pathlib import Path
from secrets import token_hex
from uuid import UUID

import pytest
from alembic import command
from fastapi.testclient import TestClient
from psycopg import sql
from pydantic import SecretStr, ValidationError
from sqlalchemy.exc import IntegrityError, ProgrammingError, TimeoutError

from codementorai import cli
from codementorai.api.middleware import RequestMiddleware
from codementorai.config import Settings
from codementorai.db.readiness import REQUIRED_REVISION
from codementorai.main import create_app


def test_backend_environment_matches_lock():
    lock = "requirements-py312.lock" if sys.version_info[:2] == (3, 12) else "requirements.lock"
    for line in (Path(__file__).resolve().parents[1] / lock).read_text().splitlines():
        if line and not line.startswith("#"):
            distribution, expected = line.split("==")
            assert version(distribution) == expected, distribution


def test_runtime_credentials_required():
    value = SecretStr(token_hex(24))
    settings = Settings(_env_file=None, postgres_password=value, postgres_runtime_password=None)
    with pytest.raises(ValueError, match="POSTGRES_RUNTIME_PASSWORD"):
        create_app(settings)
    assert settings.migration_database_url.username == settings.postgres_user
    with pytest.raises(ValidationError, match="must be different"):
        Settings(_env_file=None, postgres_password=value, postgres_runtime_password=value,
                 postgres_user="same", postgres_runtime_user="same")


def test_readiness_requires_signing_configuration(database):
    settings = database[0].model_copy(update={"auth_jwt_secret": None})
    with TestClient(create_app(settings)) as client:
        assert client.get("/api/v1/health").status_code == 200
        assert client.get("/api/v1/ready").status_code == 503


def test_old_schema_readiness_recovers(api, database, alembic_config):
    assert api.get("/api/v1/ready").status_code == 200
    command.downgrade(alembic_config, "0003")
    try:
        assert api.get("/api/v1/health").status_code == 200
        assert api.get("/api/v1/ready").status_code == 503
    finally:
        command.upgrade(alembic_config, REQUIRED_REVISION)
        cli.configure_local_runtime(database[0])
    assert api.get("/api/v1/ready").status_code == 200


@pytest.mark.parametrize("target", ["classrooms", "alembic_version"])
def test_readiness_recovers_when_grant_is_restored(api, database, target):
    settings, engine = database
    grant = "UPDATE" if target == "classrooms" else "SELECT (version_num)"

    def set_grant(action, direction):
        with engine.begin() as connection:
            connection.connection.driver_connection.execute(sql.SQL(
                "{} {} ON TABLE public.{} {} {}"
            ).format(sql.SQL(action), sql.SQL(grant), sql.Identifier(target),
                     sql.SQL(direction), sql.Identifier(settings.postgres_runtime_user)))

    set_grant("REVOKE", "FROM")
    try:
        assert api.get("/api/v1/health").status_code == 200
        assert api.get("/api/v1/ready").status_code == 503
    finally:
        set_grant("GRANT", "TO")
    assert api.get("/api/v1/ready").status_code == 200


def test_readiness_recovers_when_database_becomes_writable(api, database):
    settings, engine = database
    def change(clause):
        with engine.begin() as connection:
            connection.connection.driver_connection.execute(sql.SQL(
                "ALTER ROLE {} IN DATABASE {} {}"
            ).format(sql.Identifier(settings.postgres_runtime_user), sql.Identifier(settings.postgres_db),
                     sql.SQL(clause)))
        api.app.state.database.engine.dispose()

    change("SET default_transaction_read_only TO on")
    try:
        assert api.get("/api/v1/health").status_code == 200
        assert api.get("/api/v1/ready").status_code == 503
    finally:
        change("RESET default_transaction_read_only")
    assert api.get("/api/v1/ready").status_code == 200


@pytest.mark.parametrize(("failure", "status"), [
    (TimeoutError("private pool details"), 503),
    (ProgrammingError("private sql", {"password": "private parameter"}, ValueError("private sql")), 500),
    (IntegrityError("private sql", {"password": "private parameter"}, ValueError("private sql")), 500),
])
def test_error_classification_and_safe_correlation(database, capsys, failure, status):
    app = create_app(database[0])

    @app.get("/private/{resource_id}")
    def fail(resource_id: str):
        raise failure

    with TestClient(app) as client:
        response = client.get("/private/private-path?key=private-query")
        assert response.status_code == status
        assert response.json()["error"]["code"] == ("database_unavailable" if status == 503 else "internal_error")
        request_id = response.headers["x-request-id"]
        assert UUID(request_id).hex == request_id
    logs = capsys.readouterr().out
    entry = next(json.loads(line) for line in logs.splitlines() if request_id in line)
    assert entry["route"] == "/private/{resource_id}"
    assert entry["error_type"] == type(failure).__name__
    for private in ("private pool details", "private sql", "private parameter", "private-path", "private-query"):
        assert private not in logs + response.text


@pytest.mark.parametrize("declared", [True, False])
@pytest.mark.parametrize("length", [127, 128, 129])
def test_body_size_before_json_parsing(database, declared, length):
    app = create_app(database[0].model_copy(update={"max_request_body_bytes": 128}))

    @app.post("/test-json")
    def check(payload: dict):
        return payload

    raw = b'{"ok":true}'.ljust(length)
    assert len(raw) == length
    with TestClient(app) as client:
        response = client.post("/test-json", content=raw if declared else iter([raw[:65], raw[65:]]),
                               headers={"Content-Type": "application/json"})
        assert response.status_code == (413 if length > 128 else 200)
        if length > 128:
            assert response.json()["error"]["code"] == "request_too_large"
        else:
            assert response.json() == {"ok": True}


def test_size_stops_reading_stream_on_overflow():
    received, sent = [], []
    frames = iter([
        {"type": "http.request", "body": b"ab", "more_body": True},
        {"type": "http.request", "body": b"cd", "more_body": True},
        {"type": "http.request", "body": b"unread", "more_body": False},
    ])

    async def receive():
        frame = next(frames)
        received.append(frame)
        return frame

    async def send(message):
        sent.append(message)

    async def downstream(*args):
        pytest.fail("Oversized data reached the JSON layer")

    middleware = RequestMiddleware(downstream, max_body_bytes=3)
    asyncio.run(middleware({"type": "http", "headers": []}, receive, send))
    assert len(received) == 2
    assert sent[0]["status"] == 413
