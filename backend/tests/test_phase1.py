from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from fastapi.testclient import TestClient

from app.api import health
from app.db.models import Base
from app.db.session import get_engine
from app.main import app


def test_migration_matches_models_and_reverses():
    cfg = Config("alembic.ini")
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")
    with get_engine().connect() as conn:
        assert compare_metadata(MigrationContext.configure(conn), Base.metadata) == []
    command.downgrade(cfg, "base")
    command.upgrade(cfg, "head")


def test_health_ok(monkeypatch):
    monkeypatch.setattr(health, "check_qdrant", lambda: True)
    r = TestClient(app).get("/api/v1/health")
    assert r.status_code == 200 and r.json()["checks"]["database"] is True


def test_health_degraded(monkeypatch):
    monkeypatch.setattr(health, "check_qdrant", lambda: False)
    r = TestClient(app).get("/api/v1/health")
    assert r.status_code == 503 and r.json()["status"] == "degraded"
