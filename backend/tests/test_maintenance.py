from secrets import token_hex
from uuid import UUID

import psycopg
import pytest
from psycopg import sql
from pydantic import SecretStr
from sqlalchemy import text

from codementorai.db import maintenance
from codementorai.submissions import worker
from test_classrooms import code_for
from test_submissions import created, people, prepared, runtime, success  # noqa: F401


@pytest.fixture
def operator(database):
    local, _ = database
    settings = local.model_copy(update={
        "postgres_maintenance_user": local.postgres_db + "_maintenance",
        "postgres_maintenance_password": SecretStr(token_hex(32)),
    })
    maintenance.configure(settings)
    try:
        yield settings
    finally:
        with maintenance.connect(settings, provisioning=True) as admin:
            role = sql.Identifier(settings.postgres_maintenance_user)
            admin.execute(sql.SQL("DROP OWNED BY {}").format(role))
            admin.execute(sql.SQL("DROP ROLE {}").format(role))


def test_retention_limits_dry_run_and_preserves_live_token_families(api, people, operator, database):
    _, engine = database
    with engine.begin() as db:
        sessions = db.execute(text("SELECT id FROM refresh_sessions ORDER BY id LIMIT 2")).scalars().all()
        db.execute(text("""UPDATE refresh_sessions SET created_at = now() - interval '15 days',
                           expires_at = now() - interval '10 days' WHERE id = :id"""), {"id": sessions[0]})
        db.execute(text("UPDATE refresh_tokens SET consumed_at = now() - interval '1 day'"))
        db.execute(text("UPDATE auth_login_limits SET expires_at = now() - interval '10 days'"))
    with maintenance.connect(operator) as connection:
        assert maintenance.clean(connection, "login", days=None, limit=1, apply=False) == 1
        assert maintenance.clean(connection, "login", days=None, limit=1, apply=True) == 1
        assert maintenance.clean(connection, "sessions", days=None, limit=10, apply=True) == 0
        assert maintenance.clean(connection, "refresh_tokens", days=None, limit=10, apply=True) == 1
        assert maintenance.clean(connection, "sessions", days=None, limit=10, apply=True) == 1
        assert maintenance.clean(connection, "sessions", days=None, limit=10, apply=True) == 0
        with pytest.raises(ValueError):
            maintenance.clean(connection, "refresh_tokens", days=0, limit=10, apply=True)
        with pytest.raises(ValueError):
            maintenance.clean(connection, "login", days=7, limit=1001, apply=True)
    with engine.begin() as db:
        surviving = db.execute(text("SELECT count(*) FROM refresh_tokens WHERE session_id=:id"),
                               {"id": sessions[1]}).scalar_one()
        assert surviving == 1


def test_cleanup_preserves_academic_records_and_denies_source(api, people, prepared, runtime, operator, database):
    room, _, _, _ = prepared
    code_for(api, people["Teacher"], room)
    item = created(api, people, prepared)
    claim = worker.claim(runtime)
    assert worker.finish(runtime, claim, success(claim))
    _, engine = database
    params = {"id": UUID(item["id"])}
    with engine.begin() as db:
        db.execute(text("UPDATE submissions SET completed_at=now()-interval '45 days' WHERE id=:id"), params)
        db.execute(text("""UPDATE submission_diagnoses SET status='available', category='correct',
                        reason='correct', attempts=1, completed_at=now()-interval '45 days' WHERE submission_id=:id"""), params)
        db.execute(text("""UPDATE classroom_join_codes SET created_at=now()-interval '15 days',
                        expires_at=now()-interval '10 days'"""))
        db.execute(text("UPDATE auth_audit_events SET created_at=now()-interval '400 days'"))
    with maintenance.connect(operator) as connection:
        for category in ("join_codes", "jobs", "diagnostics", "audit"):
            assert maintenance.clean(connection, category, days=None, limit=1, apply=True) == 1
        for category in ("join_codes", "jobs", "diagnostics"):
            assert maintenance.clean(connection, category, days=None, limit=1, apply=True) == 0
        with pytest.raises(psycopg.errors.InsufficientPrivilege), connection.transaction():
            connection.execute("SELECT source_code FROM public.submissions LIMIT 1")
        with pytest.raises(psycopg.errors.InsufficientPrivilege), connection.transaction():
            connection.execute("DELETE FROM public.submissions")
    with engine.begin() as db:
        assert db.execute(text("SELECT score FROM submissions WHERE id=:id"), params).scalar_one() == 100
        assert db.execute(text("SELECT category FROM submission_diagnoses WHERE submission_id=:id"), params).scalar_one() == "correct"
        assert db.execute(text("SELECT count(*) FROM submission_test_results WHERE submission_id=:id"), params).scalar_one() == 2
