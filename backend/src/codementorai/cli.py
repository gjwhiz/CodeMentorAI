import argparse
import sys
import warnings
from getpass import GetPassWarning, getpass

import psycopg
from psycopg import sql
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from codementorai.api.errors import ApiError
from codementorai.auth.access import lock_account_administration
from codementorai.auth.accounts import create_user
from codementorai.auth.models import Role, User
from codementorai.auth.schemas import CreateUser, MAX_PASSWORD_LENGTH, MIN_NEW_PASSWORD_LENGTH
from codementorai.auth.security import hash_password
from codementorai.config import Settings
from codementorai.db import maintenance
from codementorai.db.permissions import RUNTIME_TABLE_PRIVILEGES
from codementorai.db.session import Database


def bootstrap_admin(settings: Settings, values: CreateUser) -> None:
    if values.role != Role.ADMIN:
        raise ValueError("Initial account must be an administrator.")
    encoded = hash_password(values.temporary_password.get_secret_value())
    database = Database(settings)
    try:
        with database.session.begin() as db:
            lock_account_administration(db)
            if db.scalar(select(User.id).limit(1)) is not None:
                raise ValueError("Initial provisioning requires an empty users table.")
            create_user(db, values, actor_id=None, password_hash=encoded)
    finally:
        database.close()


def configure_local_runtime(settings: Settings) -> None:
    if settings.postgres_host not in {"127.0.0.1", "localhost", "::1"}:
        raise ValueError("Local role provisioning requires a loopback PostgreSQL host.")
    if settings.postgres_runtime_password is None:
        raise ValueError("Set POSTGRES_RUNTIME_PASSWORD in the private environment.")
    name = settings.postgres_runtime_user
    role = sql.Identifier(name)
    with psycopg.connect(
        host=settings.postgres_host,
        port=settings.postgres_port,
        dbname=settings.postgres_db,
        user=settings.postgres_user,
        password=settings.postgres_password.get_secret_value(),
        connect_timeout=2,
    ) as connection, connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT rolsuper OR rolcreaterole OR rolcreatedb OR rolreplication OR rolbypassrls
                OR EXISTS (SELECT 1 FROM pg_auth_members WHERE member = pg_roles.oid)
            FROM pg_roles WHERE rolname = %s
            """,
            (name,),
        )
        existing = cursor.fetchone()
        if existing is None:
            cursor.execute(sql.SQL("CREATE ROLE {} NOINHERIT").format(role))
        elif existing[0]:
            raise ValueError("The configured runtime role has elevated privileges or memberships.")
        verifier = connection.pgconn.encrypt_password(
            settings.postgres_runtime_password.get_secret_value().encode(), name.encode(), b"scram-sha-256"
        ).decode()
        cursor.execute(sql.SQL("ALTER ROLE {} LOGIN PASSWORD {}").format(role, sql.Literal(verifier)))
        cursor.execute(
            sql.SQL("GRANT CONNECT ON DATABASE {} TO {}").format(
                sql.Identifier(settings.postgres_db), role
            )
        )
        cursor.execute(sql.SQL("GRANT USAGE ON SCHEMA public TO {}").format(role))
        for table, privileges in RUNTIME_TABLE_PRIVILEGES.items():
            cursor.execute(sql.SQL("GRANT {} ON TABLE {}.{} TO {}").format(
                sql.SQL(", ").join(map(sql.SQL, privileges)),
                sql.Identifier("public"), sql.Identifier(table), role,
            ))
        cursor.execute(sql.SQL(
            "GRANT SELECT (version_num) ON TABLE public.alembic_version TO {}"
        ).format(role))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="codementorai")
    commands = parser.add_subparsers(dest="command", required=True)
    initial = commands.add_parser("init-admin", help="Create the first administrator")
    initial.add_argument("--email", required=True)
    initial.add_argument("--full-name", required=True)
    commands.add_parser("configure-local-runtime", help="Grant local PostgreSQL runtime permissions")
    commands.add_parser("configure-local-maintenance", help="Provision a distinct local maintenance role")
    retention = commands.add_parser("retention", help="Inspect or apply one bounded operational retention batch")
    retention.add_argument("category", choices=maintenance.TARGETS)
    retention.add_argument("--days", type=int)
    retention.add_argument("--limit", type=int, default=500)
    retention.add_argument("--apply", action="store_true")
    args = parser.parse_args(argv)
    try:
        settings = Settings()
        if args.command == "configure-local-runtime":
            configure_local_runtime(settings)
            print("Local runtime role configured.")
        elif args.command == "configure-local-maintenance":
            maintenance.configure(settings)
            print("Local maintenance role configured.")
        elif args.command == "retention":
            with maintenance.connect(settings) as connection:
                count = maintenance.clean(connection, args.category, days=args.days, limit=args.limit, apply=args.apply)
            print(f"{args.category}: {count} rows " + ("processed." if args.apply else "eligible in this batch."))
        else:
            if not sys.stdin.isatty():
                raise ValueError("Initial administrator provisioning requires an interactive terminal.")
            with warnings.catch_warnings():
                warnings.simplefilter("error", GetPassWarning)
                password = getpass(
                    f"Temporary password ({MIN_NEW_PASSWORD_LENGTH} to {MAX_PASSWORD_LENGTH} characters): "
                )
                confirmation = getpass("Confirm temporary password: ")
            if password != confirmation:
                raise ValueError("Passwords do not match.")
            values = CreateUser(
                email=args.email, full_name=args.full_name, role=Role.ADMIN,
                temporary_password=password,
            )
            bootstrap_admin(settings, values)
            print("Initial administrator created. Change the temporary password after login.")
    except (ValidationError, ValueError, ApiError, psycopg.Error, SQLAlchemyError, GetPassWarning, EOFError):
        print("Provisioning failed. Check configuration, input requirements and database state.", file=sys.stderr)
        return 1
    return 0
