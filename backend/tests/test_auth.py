from concurrent.futures import ThreadPoolExecutor
from datetime import timedelta
from secrets import token_hex
from types import SimpleNamespace
from uuid import UUID, uuid4

import jwt
import pytest
from alembic import command
from fastapi.testclient import TestClient
from pydantic import SecretStr, ValidationError
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from codementorai import cli
from codementorai.auth.models import AuditEvent, RefreshSession, RefreshToken, Role, User, utc_now
from codementorai.auth.schemas import CreateUser
from codementorai.auth.security import ALGORITHM, AUDIENCE, ISSUER, token_hash
from codementorai.config import Settings
from codementorai.main import create_app

ORIGIN = "http://127.0.0.1:8000"
BROWSER = {"Origin": ORIGIN, "X-CSRF-Protection": "1"}
ADMIN = "admin@example.com"
TEACHER = "teacher@example.com"
STUDENT = "student@example.com"
TEMPORARY = "temporary-test-password-1"
PERMANENT = "permanent-test-password-2"
RESET = "temporary-reset-password-3"
COOKIE = "codementor_refresh"


def bootstrap(settings):
    cli.bootstrap_admin(settings, CreateUser(
        email=ADMIN, full_name="Initial Administrator", role=Role.ADMIN, temporary_password=TEMPORARY,
    ))


def bearer(token):
    return {"Authorization": "Bearer " + token}


def login(api, email, password=PERMANENT, headers=BROWSER):
    return api.post("/api/v1/auth/login", headers=headers, json={"email": email, "password": password})


def access(response):
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "no-store"
    payload = response.json()
    assert payload["token_type"] == "bearer"
    assert 0 < payload["expires_in"] <= 900
    return payload["access_token"]


def change_password(api, token, old=TEMPORARY, new=PERMANENT):
    return api.post("/api/v1/auth/change-password", headers=bearer(token), json={
        "current_password": old, "new_password": new,
    })


def create_account(api, token, email, role):
    return api.post("/api/v1/admin/users", headers=bearer(token), json={
        "email": email, "full_name": "Example Account", "role": role, "temporary_password": TEMPORARY,
    })


def me(api, token):
    return api.get("/api/v1/auth/me", headers=bearer(token))


@pytest.fixture
def admin(api, database):
    bootstrap(database[0])
    temporary = access(login(api, ADMIN, TEMPORARY))
    assert change_password(api, temporary).status_code == 204
    return access(login(api, ADMIN))


@pytest.mark.parametrize("role,email", [("admin", ADMIN), ("teacher", TEACHER), ("student", STUDENT)])
def test_login_roles(api, admin, role, email):
    if role != "admin":
        assert create_account(api, admin, email, role).status_code == 201
        assert change_password(api, access(login(api, email, TEMPORARY))).status_code == 204
    response = login(api, " " + email.upper() + " ")
    claims = me(api, access(response)).json()
    assert claims["role"] == role
    assert claims["email"] == email
    assert claims["must_change_password"] is False


def test_generic_login_failures(api, admin):
    user_id = create_account(api, admin, STUDENT, "student").json()["id"]
    assert api.patch(f"/api/v1/admin/users/{user_id}", headers=bearer(admin),
                     json={"is_active": False}).status_code == 200
    failures = [login(api, ADMIN, "wrong"), login(api, "unknown@example.com"), login(api, STUDENT, TEMPORARY)]
    assert all(response.status_code == 401 for response in failures)
    assert all(response.json() == failures[0].json() for response in failures)
    assert all("set-cookie" not in response.headers for response in failures)


def test_invalid_and_expired_jwt(api, admin, database):
    now = utc_now()
    settings, _ = database
    claims = jwt.decode(admin, settings.signing_key, algorithms=[ALGORITHM], audience=AUDIENCE)
    expired = jwt.encode(dict(claims, iat=now - timedelta(minutes=5), exp=now - timedelta(seconds=1)),
                         settings.signing_key, algorithm=ALGORITHM)
    invalid_audience = jwt.encode(dict(claims, aud="different-service"), settings.signing_key,
                                  algorithm=ALGORITHM)
    invalid_issuer = jwt.encode(dict(claims, iss=ISSUER + "-other"), settings.signing_key,
                                algorithm=ALGORITHM)
    for token in (expired, invalid_audience, invalid_issuer, "not-a-jwt", admin + "x"):
        assert me(api, token).status_code == 401


def test_refresh_rotation_reuse_and_hashes(api, admin, database):
    old_refresh = api.cookies.get(COOKIE)
    rotated = api.post("/api/v1/auth/refresh", headers=BROWSER)
    latest = access(rotated)
    new_refresh = api.cookies.get(COOKIE)
    assert new_refresh != old_refresh and latest != admin
    assert new_refresh not in rotated.text
    assert me(api, latest).status_code == 200
    with Session(database[1]) as db:
        old, new = (db.get(RefreshToken, token_hash(value)) for value in (old_refresh, new_refresh))
        assert old.consumed_at is not None and new.consumed_at is None
        assert old.session_id == new.session_id
        session = db.get(RefreshSession, new.session_id)
        assert session.expires_at - session.created_at == timedelta(days=7)
    replay = api.post("/api/v1/auth/refresh", headers={**BROWSER, "Cookie": f"{COOKIE}={old_refresh}"})
    assert replay.status_code == 401
    assert me(api, latest).status_code == 401
    assert me(api, admin).status_code == 401
    assert api.post("/api/v1/auth/refresh", headers={
        **BROWSER, "Cookie": f"{COOKIE}={new_refresh}",
    }).status_code == 401
    with Session(database[1]) as db:
        assert "refresh_reuse_detected" in db.scalars(select(AuditEvent.action)).all()


def test_logout_and_session_revocation(api, admin):
    refresh = api.cookies.get(COOKIE)
    assert api.post("/api/v1/auth/logout", headers=BROWSER).status_code == 204
    assert not api.cookies.get(COOKIE)
    assert me(api, admin).status_code == 401
    assert api.post("/api/v1/auth/refresh", headers={**BROWSER, "Cookie": f"{COOKIE}={refresh}"}).status_code == 401
    assert api.post("/api/v1/auth/logout", headers=BROWSER).status_code == 204


def test_temporary_password_enforced_and_sessions_revoked(api, database):
    bootstrap(database[0])
    first = access(login(api, ADMIN, TEMPORARY))
    second = access(login(api, ADMIN, TEMPORARY))
    assert me(api, first).json()["must_change_password"] is True
    restricted = api.get("/api/v1/admin/users", headers=bearer(first))
    assert restricted.status_code == 403
    assert restricted.json()["error"]["code"] == "password_change_required"
    assert create_account(api, first, TEACHER, "teacher").status_code == 403
    assert change_password(api, first, old="incorrect").status_code == 401
    assert change_password(api, first, new=TEMPORARY).status_code == 422
    assert change_password(api, first).status_code == 204
    assert me(api, first).status_code == me(api, second).status_code == 401
    assert login(api, ADMIN, TEMPORARY).status_code == 401
    assert me(api, access(login(api, ADMIN))).json()["must_change_password"] is False


def test_admin_management_and_confidentiality(api, admin, database):
    new = create_account(api, admin, "  TEACHER@Example.COM ", "teacher")
    assert new.status_code == 201
    user = new.json()
    assert set(user) == {
        "id", "full_name", "email", "role", "is_active", "must_change_password", "created_at", "updated_at",
    }
    assert user["email"] == TEACHER
    assert TEMPORARY not in new.text
    assert create_account(api, admin, TEACHER, "student").status_code == 409
    path = f"/api/v1/admin/users/{user['id']}"
    assert api.get(path, headers=bearer(admin)).json() == user
    assert len(api.get("/api/v1/admin/users?limit=1", headers=bearer(admin)).json()) == 1
    updated = api.patch(path, headers=bearer(admin), json={"full_name": "Renamed"})
    assert updated.json()["full_name"] == "Renamed"
    assert api.patch(path, headers=bearer(admin), json={"email": ADMIN}).status_code == 409
    teacher = access(login(api, TEACHER, TEMPORARY))
    assert api.post(path + "/reset-password", headers=bearer(admin),
                    json={"temporary_password": RESET}).status_code == 204
    assert me(api, teacher).status_code == 401
    assert login(api, TEACHER, TEMPORARY).status_code == 401
    assert login(api, TEACHER, RESET).json()["must_change_password"] is True
    with Session(database[1]) as db:
        user = db.get(User, UUID(user["id"]))
        assert user.password_hash.startswith("$argon2id$")
        assert RESET not in user.password_hash
        events = db.scalars(select(AuditEvent)).all()
        assert {"initial_admin_created", "account_created", "account_updated", "password_reset"} <= {
            event.action for event in events
        }
        assert all(RESET not in event.action and TEMPORARY not in event.action for event in events)


@pytest.mark.parametrize("role,email", [("teacher", TEACHER), ("student", STUDENT)])
def test_rbac_and_privilege_escalation(api, admin, role, email):
    target = create_account(api, admin, email, role).json()["id"]
    assert change_password(api, access(login(api, email, TEMPORARY))).status_code == 204
    token = access(login(api, email))
    headers = bearer(token)
    path = f"/api/v1/admin/users/{target}"
    assert api.get("/api/v1/admin/users", headers=headers).status_code == 403
    assert api.get(path, headers=headers).status_code == 403
    assert api.patch(path, headers=headers, json={"role": "admin"}).status_code == 403
    assert api.post(path + "/reset-password", headers=headers,
                    json={"temporary_password": RESET}).status_code == 403
    assert create_account(api, token, "extra@example.com", "admin").status_code == 403
    assert api.post("/api/v1/auth/change-password", headers=headers, json={
        "current_password": PERMANENT, "new_password": RESET, "role": "admin",
    }).status_code == 422
    assert me(api, token).json()["role"] == role
    assert api.post("/api/v1/auth/register", json={}).status_code == 404


@pytest.mark.parametrize("changes", [{"is_active": False}, {"role": "admin"}, {"email": "new@example.com"}])
def test_sensitive_updates_immediately_revoke_access(api, admin, changes):
    user_id = create_account(api, admin, TEACHER, "teacher").json()["id"]
    token = access(login(api, TEACHER, TEMPORARY))
    refresh = api.cookies.get(COOKIE)
    assert api.patch(f"/api/v1/admin/users/{user_id}", headers=bearer(admin), json=changes).status_code == 200
    assert me(api, token).status_code == 401
    assert api.post("/api/v1/auth/refresh", headers={**BROWSER, "Cookie": f"{COOKIE}={refresh}"}).status_code == 401


def test_last_admin_guard_and_concurrent_demotions(api, admin):
    first_id = me(api, admin).json()["id"]
    for change in ({"role": "teacher"}, {"is_active": False}):
        response = api.patch(f"/api/v1/admin/users/{first_id}", headers=bearer(admin), json=change)
        assert response.status_code == 409 and response.json()["error"]["code"] == "last_admin"
    second_id = create_account(api, admin, TEACHER, "admin").json()["id"]
    assert change_password(api, access(login(api, TEACHER, TEMPORARY))).status_code == 204
    second = access(login(api, TEACHER))

    def demote(target):
        user_id, token = target
        return api.patch(f"/api/v1/admin/users/{user_id}", headers=bearer(token), json={"role": "teacher"})

    with ThreadPoolExecutor(max_workers=2) as pool:
        responses = list(pool.map(demote, [(first_id, admin), (second_id, second)]))
    assert sorted(response.status_code for response in responses) == [200, 409]


def test_login_throttle_is_shared_and_generic(api, database):
    for _ in range(8):
        assert login(api, STUDENT, "wrong").status_code == 401
    with TestClient(create_app(database[0]), base_url=ORIGIN) as second_app:
        response = login(second_app, STUDENT, "wrong")
    assert response.status_code == 429
    assert response.headers["retry-after"] == "300"


def test_csrf_and_cookie_attributes(api, database):
    bootstrap(database[0])
    for headers in ({}, {"Origin": ORIGIN}, {**BROWSER, "Origin": "https://other.example"}):
        assert login(api, ADMIN, TEMPORARY, headers).status_code == 403

    response = login(api, ADMIN, TEMPORARY)
    cookie = response.headers["set-cookie"].lower()
    assert all(flag in cookie for flag in ("httponly", "samesite=strict", "path=/api/v1/auth"))
    assert "domain=" not in cookie and "; secure" not in cookie
    assert api.post("/api/v1/auth/refresh", headers={"Origin": ORIGIN}).status_code == 403
    assert api.post("/api/v1/auth/logout", headers={**BROWSER, "Origin": "https://other.example"}).status_code == 403
    assert api.post("/api/v1/auth/refresh", headers=BROWSER).status_code == 200

    origin = "https://app.example.com"
    secure = database[0].model_copy(update={"auth_origin": origin, "auth_cookie_secure": True})
    with TestClient(create_app(secure), base_url=origin) as secure_api:
        response = login(secure_api, ADMIN, TEMPORARY, {**BROWSER, "Origin": origin})
        cookie = response.headers["set-cookie"].lower()
        assert "__secure-codementor_refresh=" in cookie and "; secure" in cookie

    with pytest.raises(ValidationError):
        Settings(_env_file=None, postgres_password=SecretStr(token_hex(24)),
                 auth_origin="http://app.example.com", auth_cookie_secure=False)


def test_interactive_initial_admin_cli_and_role_privileges(database, monkeypatch, capsys):
    settings, engine = database
    short, minimum = "Seven-7", "NewPass8"
    values = iter([short, short, minimum, minimum, minimum, minimum])
    monkeypatch.setattr(cli, "Settings", lambda: settings)
    monkeypatch.setattr(cli.sys, "stdin", SimpleNamespace(isatty=lambda: True))
    monkeypatch.setattr(cli, "getpass", lambda prompt: next(values))
    args = ["init-admin", "--email", ADMIN, "--full-name", "Initial Administrator"]
    assert cli.main(args) == 1
    assert cli.main(args) == 0
    assert cli.main(args) == 1
    output = capsys.readouterr()
    assert all(value not in output.out + output.err for value in (short, minimum))
    with engine.connect() as connection:
        assert connection.execute(text(
            "SELECT has_schema_privilege(:role, 'public', 'CREATE'), "
            "has_table_privilege(:role, 'auth_audit_events', 'SELECT'), "
            "has_table_privilege(:role, 'auth_audit_events', 'INSERT')"
        ), {"role": settings.postgres_runtime_user}).one() == (False, False, True)


def test_alembic_upgrade_and_downgrade(database, alembic_config):
    settings, engine = database
    config = alembic_config
    command.downgrade(config, "0001")
    with engine.connect() as connection:
        assert connection.scalar(text("SELECT to_regclass('public.users')")) is None
        assert connection.scalar(text("SELECT version_num FROM alembic_version")) == "0001"
    command.upgrade(config, "head")
    command.check(config)
    with engine.connect() as connection:
        assert connection.scalar(text("SELECT version_num FROM alembic_version")) == "0007"
    cli.configure_local_runtime(settings)


def test_new_password_length_boundaries_in_account_lifecycle(api, admin):
    short = "Seven-7"
    temporary = "NewPass8"
    permanent = "FreshPwd"
    replacement = "ResetPwd"
    max_length = "p" * 128
    too_long = max_length + "p"
    headers = bearer(admin)

    def rejected(response, supplied):
        assert response.status_code == 422
        assert response.json() == {"error": {
            "code": "invalid_password_length",
            "message": "Use 8 to 128 characters for a new password.",
        }}
        assert supplied not in response.text

    create = {"email": STUDENT, "full_name": "Password Boundary", "role": "student"}
    for password in (short, too_long):
        rejected(api.post("/api/v1/admin/users", headers=headers,
                          json=create | {"temporary_password": password}), password)
    account = api.post("/api/v1/admin/users", headers=headers,
                       json=create | {"temporary_password": temporary})
    assert account.status_code == 201
    student = access(login(api, STUDENT, temporary))
    assert me(api, student).json()["must_change_password"]

    for password in (short, too_long):
        rejected(change_password(api, student, old=temporary, new=password), password)
    assert change_password(api, student, old=temporary, new=permanent).status_code == 204
    assert me(api, student).status_code == 401
    student = access(login(api, STUDENT, permanent))
    assert not me(api, student).json()["must_change_password"]

    reset_url = f"/api/v1/admin/users/{account.json()['id']}/reset-password"
    for password in (short, too_long):
        rejected(api.post(reset_url, headers=headers, json={"temporary_password": password}), password)
    assert api.post(reset_url, headers=headers, json={"temporary_password": replacement}).status_code == 204
    assert me(api, student).status_code == 401
    student = access(login(api, STUDENT, replacement))
    assert me(api, student).json()["must_change_password"]
    assert change_password(api, student, old=replacement, new=max_length).status_code == 204
    assert not me(api, access(login(api, STUDENT, max_length))).json()["must_change_password"]
