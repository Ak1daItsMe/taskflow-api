import itertools
import logging
import os
import tempfile
from pathlib import Path
from typing import Any

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import event, text

PROJECT_ROOT = Path(__file__).resolve().parent.parent

# База для тестов выбирается до импорта приложения: настройки читают DATABASE_URL при импорте.
# По умолчанию это временный файл SQLite, поэтому pytest запускается без Docker.
# Переменная TEST_DATABASE_URL позволяет прогнать те же тесты на PostgreSQL.
if os.environ.get("TEST_DATABASE_URL"):
    test_database_url = os.environ["TEST_DATABASE_URL"]
else:
    _database_file = Path(tempfile.mkdtemp(prefix="taskflow-tests-")) / "test.db"
    test_database_url = f"sqlite:///{_database_file.as_posix()}"
os.environ["DATABASE_URL"] = test_database_url

from app.database import Base, engine  # noqa: E402
from app.main import app  # noqa: E402

# Собственный обработчик приложения в тестах не нужен: записи собирает caplog.
for _handler in list(logging.getLogger().handlers):
    if _handler.name == "taskflow":
        logging.getLogger().removeHandler(_handler)

RESOURCES = ["users", "projects", "labels", "tasks", "comments"]
IS_POSTGRES = engine.dialect.name == "postgresql"


@pytest.fixture(scope="session", autouse=True)
def migrated_database():
    """Разворачивает схему миграцией Alembic до тестов и сворачивает её после."""
    if engine.dialect.name == "sqlite":

        @event.listens_for(engine, "connect")
        def enable_foreign_keys(dbapi_connection, _connection_record):
            dbapi_connection.execute("PRAGMA foreign_keys=ON")

    alembic_config = Config(str(PROJECT_ROOT / "alembic.ini"))
    # Миграции выполняются в одном процессе с приложением, настраивать журнал повторно не нужно.
    alembic_config.attributes["configure_logger"] = False
    command.upgrade(alembic_config, "head")
    yield
    command.downgrade(alembic_config, "base")
    engine.dispose()


@pytest.fixture(autouse=True)
def clean_tables():
    with engine.begin() as connection:
        if connection.dialect.name == "postgresql":
            connection.execute(
                text(
                    "TRUNCATE TABLE users, projects, labels, tasks, comments "
                    "RESTART IDENTITY CASCADE"
                )
            )
        else:
            for table in reversed(Base.metadata.sorted_tables):
                connection.execute(table.delete())
    yield


@pytest.fixture
def client():
    with TestClient(app) as test_client:
        yield test_client


class Api:
    """Создаёт записи через API; у задач и комментариев родители создаются автоматически."""

    def __init__(self, client: TestClient) -> None:
        self.client = client
        self._counter = itertools.count(1)

    def payload(self, resource: str) -> dict[str, Any]:
        number = next(self._counter)
        if resource == "users":
            return {"email": f"user{number}@example.com", "display_name": f"User {number}"}
        if resource == "projects":
            return {"name": f"Project {number}"}
        if resource == "labels":
            return {"name": f"label-{number}"}
        if resource == "tasks":
            return {"project_id": self.make("projects")["id"], "title": f"Task {number}"}
        if resource == "comments":
            return {
                "task_id": self.make("tasks")["id"],
                "author_id": self.make("users")["id"],
                "body": f"Comment {number}",
            }
        raise ValueError(f"Unknown resource: {resource}")

    def make(self, resource: str, **overrides: Any) -> dict[str, Any]:
        response = self.client.post(f"/v1/{resource}", json={**self.payload(resource), **overrides})
        assert response.status_code == 201, response.text
        return response.json()


@pytest.fixture
def api(client) -> Api:
    return Api(client)
