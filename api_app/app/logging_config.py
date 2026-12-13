import json
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "timestamp": self.formatTime(record, "%Y-%m-%dT%H:%M:%S%z"),
            "level": record.levelname,
            "logger": record.name,
            "service": "leave-api",
            "message": record.getMessage(),
        }
        if hasattr(record, "event"):
            payload["event"] = record.event
        if hasattr(record, "actor_id"):
            payload["actor_id"] = record.actor_id
        if hasattr(record, "role"):
            payload["role"] = record.role
        if hasattr(record, "leave_id"):
            payload["leave_id"] = record.leave_id
        if hasattr(record, "detail"):
            payload["detail"] = record.detail
        if record.exc_info:
            payload["exc_info"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


def configure_logging(app) -> None:
    log_dir: Path = app.config["LOG_DIR"]
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / "api_app.log"

    level_name = app.config.get("LOG_LEVEL", "INFO").upper()
    level = getattr(logging, level_name, logging.INFO)

    root_logger = logging.getLogger()
    root_logger.setLevel(level)

    if not any(getattr(h, "_leave_api_handler", False) for h in root_logger.handlers):
        formatter = JsonFormatter()

        file_handler = RotatingFileHandler(
            log_file, maxBytes=2 * 1024 * 1024, backupCount=5, encoding="utf-8"
        )
        file_handler.setLevel(level)
        file_handler.setFormatter(formatter)
        file_handler._leave_api_handler = True

        stream_handler = logging.StreamHandler()
        stream_handler.setLevel(level)
        stream_handler.setFormatter(formatter)
        stream_handler._leave_api_handler = True

        root_logger.addHandler(file_handler)
        root_logger.addHandler(stream_handler)


def log_event(
    logger: logging.Logger,
    level: int,
    event: str,
    message: str,
    *,
    actor_id=None,
    role=None,
    leave_id=None,
    detail=None,
    exc_info=None,
) -> None:
    logger.log(
        level,
        message,
        extra={
            "event": event,
            "actor_id": actor_id,
            "role": role,
            "leave_id": leave_id,
            "detail": detail,
        },
        exc_info=exc_info,
    )
