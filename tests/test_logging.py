"""Журнал: каждый уровень появляется в своей ситуации, уровень задаётся LOG_LEVEL."""

import logging

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy.engine import Connection
from sqlalchemy.exc import OperationalError

from app import logging_config, main
from app.config import Settings
from app.logging_config import setup_logging
from tests.conftest import app

APP = "app"
MANAGED_LOGGERS = ("", "sqlalchemy.engine", *logging_config.UVICORN_LOGGERS)


def app_messages(caplog, level: int) -> list[str]:
    return [
        record.getMessage()
        for record in caplog.records
        if record.name.startswith(APP) and record.levelno == level
    ]


@pytest.fixture
def restore_logging():
    """Возвращает настройки журнала после тестов, которые их переконфигурируют."""
    root = logging.getLogger()
    levels = {name: logging.getLogger(name).level for name in MANAGED_LOGGERS}
    handlers = list(root.handlers)
    yield
    for name, level in levels.items():
        logging.getLogger(name).setLevel(level)
    for handler in list(root.handlers):
        if handler not in handlers:
            root.removeHandler(handler)


def use_log_level(monkeypatch, level: str) -> None:
    """Применяет настройки так, как это делает переменная окружения LOG_LEVEL."""
    settings = Settings(_env_file=None, database_url="sqlite://", log_level=level)
    monkeypatch.setattr(logging_config, "settings", settings)
    setup_logging()


def test_log_level_is_read_from_environment(monkeypatch):
    monkeypatch.setenv("LOG_LEVEL", "warning")
    settings = Settings(_env_file=None, database_url="sqlite://")
    assert settings.log_level == "WARNING"


def test_unknown_log_level_is_rejected_at_startup():
    with pytest.raises(ValidationError):
        Settings(_env_file=None, database_url="sqlite://", log_level="verbose")


def test_setup_logging_routes_all_loggers_to_one_level(restore_logging, monkeypatch):
    use_log_level(monkeypatch, "INFO")

    assert logging.getLogger().level == logging.INFO
    for name in logging_config.UVICORN_LOGGERS:
        lib_logger = logging.getLogger(name)
        assert lib_logger.handlers == []
        assert lib_logger.propagate is True
        # access-лог Uvicorn никогда не подробнее WARNING: его заменяет журнал приложения.
        expected = logging.WARNING if name == "uvicorn.access" else logging.INFO
        assert lib_logger.level == expected


def test_setup_logging_does_not_duplicate_handlers(restore_logging, monkeypatch):
    def own_handlers():
        return [h.name for h in logging.getLogger().handlers].count(logging_config.HANDLER_NAME)

    use_log_level(monkeypatch, "INFO")
    use_log_level(monkeypatch, "INFO")
    assert own_handlers() == 1


def test_info_logs_lifecycle_and_successful_requests(caplog):
    with caplog.at_level(logging.INFO, logger=APP), TestClient(app) as client:
        client.get("/health")

    info = app_messages(caplog, logging.INFO)
    assert "Starting TaskFlow API" in info
    assert "Database connection verified" in info
    assert "TaskFlow API stopped" in info
    assert any(message.startswith("GET /health -> 200 in ") for message in info)


def test_debug_level_adds_request_details_and_sql(restore_logging, monkeypatch, caplog):
    use_log_level(monkeypatch, "DEBUG")

    with TestClient(app) as client:
        response = client.get("/v1/projects")

    assert response.status_code == 200
    debug = app_messages(caplog, logging.DEBUG)
    assert f"Log level: {main.settings.log_level}" in debug
    assert any(message.startswith("Request GET /v1/projects from ") for message in debug)
    sql = [
        r
        for r in caplog.records
        if r.name.startswith("sqlalchemy.engine") and "SELECT" in r.getMessage()
    ]
    assert sql, "на уровне DEBUG в журнале должны быть SQL-запросы"


def test_log_level_hides_records_below_it(restore_logging, monkeypatch, caplog):
    use_log_level(monkeypatch, "WARNING")

    with TestClient(app) as client:
        client.get("/v1/projects/999999")

    assert app_messages(caplog, logging.INFO) == []
    assert app_messages(caplog, logging.DEBUG) == []
    assert any(
        m.startswith("GET /v1/projects/999999 -> 404")
        for m in app_messages(caplog, logging.WARNING)
    )


def test_warning_logs_client_errors(client, caplog):
    with caplog.at_level(logging.WARNING, logger=APP):
        client.get("/v1/projects/999999")
        client.post("/v1/projects", json={"name": ""})

    warning = app_messages(caplog, logging.WARNING)
    assert any(message.startswith("GET /v1/projects/999999 -> 404") for message in warning)
    assert any(message.startswith("Validation failed for POST /v1/projects") for message in warning)


def test_warning_logs_conflicts(api, client, caplog):
    api.make("users", email="ivan@example.com")
    body = {"email": "ivan@example.com", "display_name": "Copy"}

    with caplog.at_level(logging.WARNING, logger=APP):
        response = client.post("/v1/users", json=body)

    assert response.status_code == 409
    message = "Conflict while saving: User with this email already exists"
    assert message in app_messages(caplog, logging.WARNING)


def test_error_logs_unhandled_exception(monkeypatch, caplog):
    def boom(*args, **kwargs):
        raise RuntimeError("boom")

    monkeypatch.setattr("app.crud.get_or_404", boom)
    client_factory = TestClient(app, raise_server_exceptions=False)

    with caplog.at_level(logging.ERROR, logger=APP), client_factory as client:
        response = client.get("/v1/projects/1")

    assert response.status_code == 500
    assert response.json() == {"detail": "Internal server error"}
    error = app_messages(caplog, logging.ERROR)
    assert "Unhandled RuntimeError in GET /v1/projects/1" in error
    assert any(message.startswith("GET /v1/projects/1 -> 500") for message in error)


def test_error_logs_unavailable_database(client, monkeypatch, caplog):
    def fail(self, *args, **kwargs):
        raise OperationalError("SELECT 1", {}, Exception("connection refused"))

    monkeypatch.setattr(Connection, "execute", fail)

    with caplog.at_level(logging.ERROR, logger=APP):
        response = client.get("/health")

    assert response.status_code == 503
    assert "Database is unavailable: OperationalError" in app_messages(caplog, logging.ERROR)


def test_critical_logs_startup_failure(monkeypatch, caplog):
    monkeypatch.setattr(main, "database_ready", lambda: False)

    with caplog.at_level(logging.CRITICAL, logger=APP), pytest.raises(RuntimeError):
        with TestClient(app):
            pass

    assert "Cannot start TaskFlow API: database is unreachable" in app_messages(
        caplog, logging.CRITICAL
    )
