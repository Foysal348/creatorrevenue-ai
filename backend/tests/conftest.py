"""Pytest configuration and isolated temporary SQLite fixture."""

from pathlib import Path
import sys

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import sessionmaker

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.core.cache import shared_cache
from app.db.database import Base, build_engine, get_db, init_db
from app.main import app, rate_limiter
from app.llm.adapter import reset_model_cooldowns


@pytest.fixture(autouse=True)
def _clear_llm_model_cooldowns():
    """Keep per-process LLM timeout cooldowns from leaking between tests."""
    reset_model_cooldowns()
    yield
    reset_model_cooldowns()


@pytest.fixture()
def test_client(tmp_path, monkeypatch):
    """Provide a FastAPI TestClient backed by an isolated temporary SQLite database."""
    db_file = tmp_path / "test_creatorrevenue.db"
    test_engine = build_engine(f"sqlite:///{db_file}")
    init_db(target_engine=test_engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)

    def override_get_db():
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    monkeypatch.setattr("app.db.database.engine", test_engine)
    monkeypatch.setattr("app.db.database.SessionLocal", TestingSessionLocal)
    monkeypatch.setattr("app.services.job_service.SessionLocal", TestingSessionLocal)
    monkeypatch.setattr("app.services.job_service.should_run_inline", lambda: True)
    monkeypatch.setattr("app.api.routes.should_run_inline", lambda: True)
    rate_limiter.reset()
    shared_cache.clear()

    with TestClient(app) as client:
        yield client, TestingSessionLocal

    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=test_engine)
    test_engine.dispose()
