import json
import logging
from datetime import datetime, timezone
from logging.config import dictConfig

from starlette.types import Scope


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        return json.dumps(
            {
                "timestamp": datetime.fromtimestamp(record.created, timezone.utc).isoformat(),
                "level": record.levelname,
                "logger": record.name,
                "event": record.getMessage(),
                **{field: getattr(record, field) for field in (
                    "request_id", "route", "reason", "error_type", "sqlstate",
                ) if hasattr(record, field)},
            }
        )


def request_log_fields(scope: Scope, **details: object) -> dict[str, object]:
    route = getattr(scope.get("route"), "path", None)
    return {"request_id": scope.get("state", {}).get("request_id"),
            "route": route or "<unmatched>", **details}


def configure_logging(level: str) -> None:
    dictConfig(
        {
            "version": 1,
            "disable_existing_loggers": False,
            "formatters": {"json": {"()": JsonFormatter}},
            "handlers": {
                "console": {
                    "class": "logging.StreamHandler",
                    "formatter": "json",
                    "stream": "ext://sys.stdout",
                }
            },
            "loggers": {
                "codementorai": {
                    "handlers": ["console"],
                    "level": level,
                    "propagate": False,
                }
            },
        }
    )
