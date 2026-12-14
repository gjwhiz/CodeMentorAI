import json

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from codementorai.api.errors import DatabaseUnavailable
from codementorai.api.middleware import database_is_unavailable, safe_sqlstate
from codementorai.config import Settings
from codementorai.db.permissions import RUNTIME_TABLE_PRIVILEGES
from codementorai.db.session import Database

# Update alongside the application's required schema and migration.
REQUIRED_REVISION = "0006"
REQUIRED_GRANTS = json.dumps([
    {"relation": f"public.{table}", "privilege": privilege}
    for table, privileges in RUNTIME_TABLE_PRIVILEGES.items()
    for privilege in privileges
])
RUNTIME_ACCESS = text("""
    SELECT
        current_setting('transaction_read_only') = 'off'
        AND has_schema_privilege(current_user, 'public', 'USAGE')
        AND NOT has_schema_privilege(current_user, 'public', 'CREATE')
        AND NOT (r.rolsuper OR r.rolcreaterole OR r.rolcreatedb OR r.rolreplication OR r.rolbypassrls)
        AND NOT EXISTS (
            SELECT FROM jsonb_to_recordset(CAST(:grants AS jsonb)) AS grant_(relation text, privilege text)
            WHERE has_table_privilege(current_user, to_regclass(grant_.relation), grant_.privilege)
                IS DISTINCT FROM true
        )
    FROM pg_catalog.pg_roles AS r
    WHERE r.rolname = current_user
""")


def verify_readiness(database: Database, settings: Settings) -> None:
    if settings.auth_jwt_secret is None:
        raise DatabaseUnavailable("auth_configuration_missing")
    try:
        with database.session() as session:
            revisions = session.scalars(text("SELECT version_num FROM public.alembic_version LIMIT 2")).all()
            if revisions != [REQUIRED_REVISION]:
                raise DatabaseUnavailable("schema_incompatible")
            if not session.scalar(RUNTIME_ACCESS, {"grants": REQUIRED_GRANTS}):
                raise DatabaseUnavailable("runtime_permissions_invalid")
    except SQLAlchemyError as exc:
        state = safe_sqlstate(exc)
        if state == "42501":
            raise DatabaseUnavailable("runtime_permissions_invalid") from None
        if state in {"42P01", "42703"}:
            raise DatabaseUnavailable("schema_incompatible") from None
        if database_is_unavailable(exc):
            raise DatabaseUnavailable("connection_unavailable") from None
        raise
