"""Общие фикстуры pytest."""
from __future__ import annotations

import os
import tempfile
from pathlib import Path

os.environ["FINGAME_OFFLINE"] = "1"
os.environ.setdefault(
    "DATABASE_URL", f"sqlite:///{Path(tempfile.gettempdir()) / 'fingame_test_default.db'}"
)

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import Base, get_db
from app.main import app


@pytest.fixture
def client(tmp_path):
    engine = create_engine(
        f"sqlite:///{tmp_path / 'test.db'}",
        connect_args={"check_same_thread": False},
    )
    testing_session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = testing_session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def registered_client(client):
    response = client.post(
        "/register",
        data={
            "username": "tester",
            "password": "secret1",
            "password2": "secret1",
        },
        follow_redirects=False,
    )
    assert response.status_code == 303
    return client
