"""Bounded retention for operational data. Keep academic records intact."""
from dataclasses import dataclass

import psycopg
from psycopg import sql

from codementorai.config import Settings


@dataclass(frozen=True)
class Target:
    table: str
    key: str
    eligibility: str
    day_floor: int
    days: int
    update: str | None = None


TARGETS = {
    "login": Target("auth_login_limits", "key", "expires_at < now() - %s * interval '1 day'", 1, 7),
    "refresh_tokens": Target("refresh_tokens", "token_hash", """EXISTS (
        SELECT 1 FROM public.refresh_sessions s WHERE s.id = t.session_id
        AND s.expires_at < now() - %s * interval '1 day')""", 1, 7),
    "sessions": Target("refresh_sessions", "id", """expires_at < now() - %s * interval '1 day'
        AND NOT EXISTS (SELECT 1 FROM public.refresh_tokens rt WHERE rt.session_id = t.id)""", 1, 7),
    "join_codes": Target("classroom_join_codes", "code_hash", "expires_at < now() - %s * interval '1 day'", 1, 7),
    "jobs": Target("grading_jobs", "submission_id", """claim_token IS NULL AND available_at IS NULL
        AND EXISTS (SELECT 1 FROM public.submissions s WHERE s.id = t.submission_id
        AND s.status IN ('completed', 'failed') AND s.completed_at < now() - %s * interval '1 day')""", 1, 30),
    "diagnostics": Target("submission_diagnoses", "submission_id", """status IN ('available', 'fallback')
        AND attempts > 0 AND completed_at < now() - %s * interval '1 day'""", 1, 30, "attempts"),
    "audit": Target("auth_audit_events", "id", "created_at < now() - %s * interval '1 day'", 30, 365),
}

EXTRA_READS = {
    "submissions": ("id", "status", "completed_at"),
}


def clean(connection: psycopg.Connection, category: str, *, days: int | None, limit: int, apply: bool) -> int:
    target = TARGETS[category]
    retention = target.days if days is None else days
    if not target.day_floor <= retention <= 3650 or not 1 <= limit <= 1000:
        raise ValueError("Retention or batch size is outside the allowed range.")
    table = sql.Identifier("public", target.table)
    key = sql.Identifier(target.key)
    candidates = sql.SQL("SELECT {key} FROM {table} t WHERE {where} ORDER BY {key} LIMIT %s").format(
        table=table, key=key, where=sql.SQL(target.eligibility),
    )
    if not apply:
        action = sql.SQL("SELECT count(*) FROM picked")
    elif target.update:
        action = sql.SQL(
            "UPDATE {table} t SET {column} = 0 FROM picked WHERE t.{key} = picked.{key} AND ({where})"
        ).format(table=table, key=key, column=sql.Identifier(target.update), where=sql.SQL(target.eligibility))
    else:
        action = sql.SQL("DELETE FROM {table} t USING picked WHERE t.{key} = picked.{key} AND ({where})").format(
            table=table, key=key, where=sql.SQL(target.eligibility),
        )
    with connection.transaction(), connection.cursor() as cursor:
        cursor.execute("SET LOCAL lock_timeout = '1s'")
        cursor.execute("SET LOCAL statement_timeout = '5s'")
        if apply:
            cursor.execute("SELECT pg_advisory_xact_lock(7081748020)")
        cursor.execute(sql.SQL("WITH picked AS ({}) {}").format(candidates, action), (retention, limit, retention) if apply else (retention, limit))
        return cursor.rowcount if apply else cursor.fetchone()[0]


def connect(settings: Settings, *, provisioning: bool = False):
    if settings.postgres_host not in {"127.0.0.1", "localhost", "::1"}:
        raise ValueError("Local maintenance requires loopback PostgreSQL.")
    username = settings.postgres_maintenance_user
    password = settings.postgres_maintenance_password
    if password is None or username in {settings.postgres_user, settings.postgres_runtime_user}:
        raise ValueError("Configure separate PostgreSQL maintenance credentials.")
    return psycopg.connect(
        host=settings.postgres_host, port=settings.postgres_port, dbname=settings.postgres_db,
        user=settings.postgres_user if provisioning else username,
        password=(settings.postgres_password if provisioning else password).get_secret_value(),
        connect_timeout=2,
    )


def configure(settings: Settings):
    name = settings.postgres_maintenance_user
    role = sql.Identifier(name)
    with connect(settings, provisioning=True) as connection, connection.cursor() as cursor:
        cursor.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (name,))
        if cursor.fetchone() is not None:
            raise ValueError("Maintenance role already exists. Provision with a fresh role name.")
        cursor.execute(sql.SQL("CREATE ROLE {} NOINHERIT").format(role))
        verifier = connection.pgconn.encrypt_password(
            settings.postgres_maintenance_password.get_secret_value().encode(), name.encode(), b"scram-sha-256",
        ).decode()
        cursor.execute(sql.SQL("ALTER ROLE {} LOGIN PASSWORD {}").format(role, sql.Literal(verifier)))
        cursor.execute(sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(sql.Identifier(settings.postgres_db), role))
        cursor.execute(sql.SQL("GRANT USAGE ON SCHEMA public TO {}").format(role))
        columns = {
            "auth_login_limits": ("key", "expires_at"),
            "refresh_tokens": ("token_hash", "session_id"),
            "refresh_sessions": ("id", "expires_at"),
            "classroom_join_codes": ("code_hash", "expires_at"),
            "grading_jobs": ("submission_id", "claim_token", "available_at"),
            "submission_diagnoses": ("submission_id", "status", "attempts", "completed_at"),
            "auth_audit_events": ("id", "created_at"),
        } | EXTRA_READS
        for table, names in columns.items():
            cursor.execute(sql.SQL("GRANT SELECT ({}) ON TABLE {} TO {}").format(
                sql.SQL(", ").join(map(sql.Identifier, names)), sql.Identifier("public", table), role,
            ))
        for target in TARGETS.values():
            privilege = sql.SQL("UPDATE ({})").format(sql.Identifier(target.update)) if target.update else sql.SQL("DELETE")
            cursor.execute(sql.SQL("GRANT {} ON TABLE {} TO {}").format(
                privilege, sql.Identifier("public", target.table), role,
            ))
