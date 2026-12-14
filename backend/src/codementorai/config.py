from typing import Literal
from urllib.parse import urlsplit

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy import URL


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", hide_input_in_errors=True
    )

    postgres_host: str = Field(default="127.0.0.1", min_length=1)
    postgres_port: int = Field(default=55432, ge=1, le=65535)
    postgres_user: str = Field(default="codementorai", min_length=1)
    postgres_db: str = Field(default="codementorai", min_length=1)
    postgres_password: SecretStr = Field(min_length=16)
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"
    ml_assistance_enabled: bool = False

    postgres_runtime_user: str = Field(default="codementorai_runtime", min_length=1)
    postgres_runtime_password: SecretStr | None = Field(default=None, min_length=16)
    postgres_maintenance_user: str = Field(default="codementorai_maintenance", min_length=1)
    postgres_maintenance_password: SecretStr | None = Field(default=None, min_length=16)
    auth_jwt_secret: SecretStr | None = Field(default=None, min_length=43)
    auth_origin: str = "https://localhost"
    auth_cookie_secure: bool = True
    max_request_body_bytes: int = Field(default=128 * 1024, ge=1, le=1024 * 1024)

    @model_validator(mode="after")
    def validate_boundaries(self):
        origin = urlsplit(self.auth_origin)
        if (
            not origin.hostname or origin.username is not None or origin.password is not None
            or origin.path or origin.query or origin.fragment
            or self.auth_origin != f"{origin.scheme}://{origin.netloc}"
        ):
            raise ValueError("AUTH_ORIGIN must be a single browser origin without a path")
        _ = origin.port
        if self.auth_cookie_secure:
            if origin.scheme != "https":
                raise ValueError("Secure authentication requires an HTTPS origin")
        elif origin.scheme != "http" or origin.hostname not in {"localhost", "127.0.0.1", "::1"}:
            raise ValueError("Insecure authentication cookies are limited to loopback HTTP")
        if self.postgres_runtime_password is not None and self.postgres_runtime_user == self.postgres_user:
            raise ValueError("Runtime and migration users must be different")
        return self

    @property
    def signing_key(self) -> bytes:
        if self.auth_jwt_secret is None:
            raise ValueError("Authentication signing key is not configured")
        return self.auth_jwt_secret.get_secret_value().encode()

    @property
    def migration_database_url(self) -> URL:
        return URL.create(
            "postgresql+psycopg",
            username=self.postgres_user,
            password=self.postgres_password.get_secret_value(),
            host=self.postgres_host,
            port=self.postgres_port,
            database=self.postgres_db,
        )

    @property
    def database_url(self) -> URL:
        if self.postgres_runtime_password is None:
            raise ValueError("POSTGRES_RUNTIME_PASSWORD is required by the API.")
        if self.postgres_runtime_user == self.postgres_user:
            raise ValueError("Runtime and migration users must be different.")
        return self.migration_database_url.set(
            username=self.postgres_runtime_user,
            password=self.postgres_runtime_password.get_secret_value(),
        )
