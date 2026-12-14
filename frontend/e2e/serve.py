"""Start an isolated API and grading worker and provision browser test fixtures."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
from secrets import token_hex, token_urlsafe
import signal
import subprocess
import sys

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from pydantic import SecretStr
import psycopg
from psycopg import sql
import uvicorn

from codementorai.cli import configure_local_runtime
from codementorai.auth.accounts import create_user
from codementorai.auth.models import Role
from codementorai.auth.schemas import CreateUser
from codementorai.config import Settings
from codementorai.db.session import Database
from codementorai.main import create_app

ROOT = Path(__file__).resolve().parents[2]
ARTIFACTS = ROOT / "frontend/tmp/e2e"
ORIGIN = "http://127.0.0.1:5174"
API_PORT = 8001
BROWSER = {"Origin": ORIGIN, "X-CSRF-Protection": "1"}


@contextmanager
def isolated_database():
    local = Settings()
    name = "codementor_browser_" + token_hex(5)
    role = name + "_runtime"
    settings = local.model_copy(update={
        "postgres_db": name, "postgres_runtime_user": role,
        "postgres_runtime_password": SecretStr(token_urlsafe(32)),
        "auth_jwt_secret": SecretStr(token_urlsafe(48)),
        "auth_origin": ORIGIN, "auth_cookie_secure": False,
        "ml_assistance_enabled": os.environ.get("CODEMENTOR_TEST_ML", "true") == "true",
    })
    with psycopg.connect(host=local.postgres_host, port=local.postgres_port, dbname=local.postgres_db,
                         user=local.postgres_user, password=local.postgres_password.get_secret_value(),
                         autocommit=True) as admin:
        admin.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
        try:
            config = Config(str(ROOT / "backend/alembic.ini"))
            config.attributes["settings"] = settings
            command.upgrade(config, "head")
            configure_local_runtime(settings)
            yield settings
        finally:
            admin.execute(sql.SQL("DROP DATABASE {} WITH (FORCE)").format(sql.Identifier(name)))
            admin.execute(sql.SQL("DROP ROLE IF EXISTS {}").format(sql.Identifier(role)))


def checked(response, expected):
    if response.status_code != expected:
        raise RuntimeError(f"Fixture request failed: {response.request.method} {response.request.url.path} "
                           f"returned {response.status_code}")
    return response.json() if expected != 204 else None


def account(client, email, password):
    data = checked(client.post("/api/v1/auth/login", headers=BROWSER,
                               json={"email": email, "password": password}), 200)
    return {"Authorization": "Bearer " + data["access_token"]}


def setup_assignment(client, base, teacher, title, language, code, inputs):
    payload = {"title": title, "language": language, "tags": ["iteration"] if language == "python" else ["arithmetic"], "description": (
        "Read the supplied integers and print their sum." if language == "python"
        else "Read one integer and print twice its value."
    ), "starter_code": "# Write your solution\n" if language == "python" else "/* Write your solution */\n",
        "input_format": "Read integers from standard input.", "output_format": "Print one integer.",
        "constraints": "Inputs are signed integers."}
    assignment = checked(client.post(base + "/assignments", headers=teacher, json=payload), 201)
    version = f"{base}/assignments/{assignment['id']}/versions/{assignment['version_id']}"
    for i, (value, output) in enumerate(inputs, 1):
        case = {"position": i, "visibility": "public" if i == 1 else "hidden",
                "input": value, "expected_output": output}
        checked(client.post(version + "/tests", headers=teacher, json=case), 201)
    checked(client.post(version + "/references", headers=teacher, json={"source_code": code}), 201)
    checked(client.post(version + "/validate", headers=teacher), 200)
    checked(client.post(version + "/publish", headers=teacher), 200)


def provision(settings, app):
    password, new_password, teacher_password = (token_urlsafe(26) for _ in range(3))
    student_email = f"student-{token_hex(5)}@example.com"
    teacher_email = f"teacher-{token_hex(5)}@example.com"
    second_email = f"second-{token_hex(5)}@example.com"
    second_password = token_urlsafe(26)
    admin_email = f"admin-{token_hex(5)}@example.com"
    admin_password = token_urlsafe(26)
    with DatabaseInstance(settings) as db:
        with db.session.begin() as session:
            for name, email, role, secret in (
                ("Morgan Admin", admin_email, Role.ADMIN, admin_password),
                ("Riley Student", second_email, Role.STUDENT, second_password),
                ("Avery Student", student_email, Role.STUDENT, password),
                ("Jordan Teacher", teacher_email, Role.TEACHER, teacher_password),
            ):
                user = create_user(session, CreateUser(
                    email=email, full_name=name, role=role, temporary_password=secret,
                ), actor_id=None)
                if role == Role.TEACHER or email == second_email:
                    user.must_change_password = False

    with TestClient(app, base_url=ORIGIN) as client:
        teacher = account(client, teacher_email, teacher_password)
        codes = {}
        python = "a=list(map(int,input().split()))\ns=0\nfor x in a:\n    s+=x\nprint(s)"
        c = '#include <stdio.h>\nint main(void) { int n; if (scanf("%d", &n)!=1) return 1; printf("%d\\n", 2*n); }'
        for name, enabled in (("Algorithms Lab", True), ("Practice Lab", False)):
            room = checked(client.post("/api/v1/classrooms", headers=teacher, json={
                "name": name, "subject": "Computer science", "semester": "Winter", "academic_year": 2026,
            }), 201)
            base = "/api/v1/classrooms/" + room["id"]
            checked(client.put(base + "/ml-assistance", headers=teacher, json={"enabled": enabled}), 200)
            setup_assignment(client, base, teacher, "Sum a list" if enabled else "Practice sum",
                             "python", python, [("1 2 3", "6"), ("20 17244", "17264")])
            if enabled:
                setup_assignment(client, base, teacher, "Double an integer", "c", c, [("3", "6"), ("19387", "38774")])
            codes[name] = checked(client.post(base + "/join-code", headers=teacher, json={}), 201)["code"]

    return {"secondEmail": second_email, "secondPassword": second_password, "adminEmail": admin_email, "adminPassword": admin_password, "email": student_email, "password": password, "newPassword": new_password,
            "teacherEmail": teacher_email, "teacherPassword": teacher_password, "joinCodes": codes}


@contextmanager
def DatabaseInstance(settings):
    connection = Database(settings)
    try:
        yield connection
    finally:
        connection.close()


def serve():
    os.umask(0o077)
    ARTIFACTS.mkdir(parents=True, exist_ok=True)
    fixture = ARTIFACTS / "fixture.json"
    with isolated_database() as settings:
        app = create_app(settings)
        fixture.write_text(json.dumps(provision(settings, app)), encoding="utf-8")
        environment = os.environ | {
            "POSTGRES_DB": settings.postgres_db, "POSTGRES_RUNTIME_USER": settings.postgres_runtime_user,
            "POSTGRES_RUNTIME_PASSWORD": settings.postgres_runtime_password.get_secret_value(),
            "AUTH_JWT_SECRET": settings.auth_jwt_secret.get_secret_value(), "AUTH_ORIGIN": ORIGIN,
            "AUTH_COOKIE_SECURE": "false", "ML_ASSISTANCE_ENABLED": str(settings.ml_assistance_enabled).lower(),
        }
        child = subprocess.Popen([sys.executable, "-B", "-m", "codementorai.submissions.worker"], env=environment)
        # Uvicorn re-raises SIGTERM after its graceful shutdown. Preserve execution
        # of the outer fixture teardown by installing a returning original handler.
        previous = signal.signal(signal.SIGTERM, lambda *_: None)
        try:
            uvicorn.Server(uvicorn.Config(app, host="127.0.0.1", port=API_PORT, access_log=False)).run()
        except (KeyboardInterrupt, SystemExit):
            pass
        finally:
            signal.signal(signal.SIGTERM, previous)
            child.terminate()
            try:
                child.wait(timeout=20)
            except subprocess.TimeoutExpired:
                child.kill()
                child.wait()
            fixture.unlink(missing_ok=True)


if __name__ == "__main__":
    serve()
