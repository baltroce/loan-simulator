"""Test setup: temp SQLite file, env cleared before app imports, fresh tables per test."""

import os
import tempfile
from pathlib import Path

os.environ["DATABASE_URL"] = "sqlite:///" + (Path(tempfile.mkdtemp()) / "test.db").as_posix()
os.environ.pop("ORIGIN_SECRET", None)
os.environ.pop("CORS_ORIGIN", None)

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.db import engine  # noqa: E402
from app.main import app  # noqa: E402
from app.models import Base  # noqa: E402


@pytest.fixture(autouse=True)
def fresh_db():
    """Give every test empty tables."""
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)


@pytest.fixture
def client():
    """Test client running the app lifespan."""
    with TestClient(app) as test_client:
        yield test_client
