"""Shared test setup: a fresh database and upload folder for every test."""
import os
import tempfile

# Must be set before the app is imported, so it never touches the real database.
_tmp = tempfile.mkdtemp()
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/test.db"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.database import Base, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.routers import resumes  # noqa: E402


@pytest.fixture(autouse=True)
def fresh_db(tmp_path, monkeypatch):
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    monkeypatch.setattr(resumes, "UPLOAD_DIR", tmp_path / "uploads")
    yield
    app.dependency_overrides.clear()


@pytest.fixture
def client():
    return TestClient(app)
