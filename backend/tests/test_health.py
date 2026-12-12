import json
from secrets import token_hex

from fastapi.testclient import TestClient
from pydantic import SecretStr

from codementorai.config import Settings
from codementorai.main import create_app


def test_startup_health_and_openapi():
    app = create_app(Settings(_env_file=None, postgres_password=SecretStr(token_hex(24))))
    with TestClient(app) as client:
        assert app.state.database.engine.dialect.name == "postgresql"
        health = client.get("/api/v1/health")
        assert health.status_code == 200
        assert health.json() == {"status": "ok"}
        assert health.headers["cache-control"] == "no-store"

        assert client.get("/docs").status_code == 200
        openapi = client.get("/openapi.json").json()
        assert openapi["info"]["title"] == "CodeMentorAI API"
        assert {"200", "503"} <= openapi["paths"]["/api/v1/ready"]["get"]["responses"].keys()


def test_readiness_uses_real_postgresql():
    with TestClient(create_app()) as client:
        response = client.get("/api/v1/ready")
        assert response.status_code == 200
        assert response.json() == {"status": "ready"}
        assert response.headers["cache-control"] == "no-store"


def test_database_authentication_failure_is_redacted(capsys):
    wrong_password = token_hex(24)
    settings = Settings(
        log_level="INFO", postgres_password=SecretStr(wrong_password), postgres_runtime_password=None,
    )
    with TestClient(create_app(settings)) as client:
        response = client.get("/api/v1/ready")
        assert response.status_code == 503
        assert response.json() == {
            "error": {"code": "database_unavailable", "message": "Database is unavailable."}
        }
        assert response.headers["cache-control"] == "no-store"
        assert client.get("/api/v1/health").json() == {"status": "ok"}

    logs = capsys.readouterr()
    assert wrong_password not in response.text + logs.out + logs.err
    assert "authentication failed" not in response.text + logs.out + logs.err
    events = [json.loads(line)["event"] for line in logs.out.splitlines()]
    assert events == ["application_started", "database_readiness_failed", "application_stopped"]


def test_unexpected_error_does_not_echo_exception(capsys):
    app = create_app(Settings(_env_file=None, postgres_password=SecretStr(token_hex(24))))
    secret = "sensitive-exception-value"

    @app.get("/test-error")
    def failing_route():
        raise RuntimeError(secret)

    with TestClient(app) as client:
        response = client.get("/test-error")
        assert response.status_code == 500
        assert response.json() == {
            "error": {"code": "internal_error", "message": "Unexpected server error."}
        }

    logs = capsys.readouterr()
    assert secret not in response.text + logs.out + logs.err
    assert "unhandled_request_error" in logs.out
