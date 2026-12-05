from sqlalchemy.engine import Connection
from sqlalchemy.exc import OperationalError


def test_health_reports_healthy_database(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "up"}


def test_health_reports_unavailable_database(client, monkeypatch):
    def fail(self, *args, **kwargs):
        raise OperationalError("SELECT 1", {}, Exception("connection refused"))

    monkeypatch.setattr(Connection, "execute", fail)

    response = client.get("/health")
    assert response.status_code == 503
    assert response.json() == {"status": "error", "database": "down"}
