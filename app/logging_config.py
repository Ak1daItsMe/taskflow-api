"""Настройка журналирования: единый формат и уровень LOG_LEVEL из окружения."""

import logging
import sys

from app.config import settings

LOG_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"
DATE_FORMAT = "%Y-%m-%d %H:%M:%S"

HANDLER_NAME = "taskflow"

# Uvicorn настраивает свои логгеры до импорта приложения. Их записи передаются
# корневому логгеру, чтобы формат и уровень были общими для всего контейнера.
UVICORN_LOGGERS = ("uvicorn", "uvicorn.error", "uvicorn.asgi", "uvicorn.access")


def setup_logging() -> None:
    """Применяет уровень и формат из настроек приложения. Повторный вызов безопасен."""
    level = logging.getLevelName(settings.log_level)
    root = logging.getLogger()

    handler = next((h for h in root.handlers if h.name == HANDLER_NAME), None)
    if handler is None:
        handler = logging.StreamHandler(sys.stdout)
        handler.name = HANDLER_NAME
        handler.setFormatter(logging.Formatter(LOG_FORMAT, datefmt=DATE_FORMAT))
        root.addHandler(handler)

    root.setLevel(level)
    for name in UVICORN_LOGGERS:
        lib_logger = logging.getLogger(name)
        lib_logger.handlers.clear()
        lib_logger.propagate = True
        lib_logger.setLevel(level)

    # Собственный журнал запросов заменяет access-лог Uvicorn, иначе строки дублируются.
    logging.getLogger("uvicorn.access").setLevel(max(level, logging.WARNING))

    # SQL-запросы появляются в журнале только на уровне DEBUG.
    logging.getLogger("sqlalchemy.engine").setLevel(
        logging.INFO if level <= logging.DEBUG else logging.WARNING
    )
