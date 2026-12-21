"""Shared pytest fixtures for Cadence backend test suite."""

from __future__ import annotations

import os
import tempfile
from collections.abc import Generator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.database import Base, init_database
from app.core.email import TEST_OUTBOX
from app.core.rate_limiter import get_rate_limiter
from app.core.redis_client import configure_cache
from app.main import create_app


@pytest.fixture()
def tmp_upload_dir() -> Generator[Path, None, None]:
    with tempfile.TemporaryDirectory() as d:
        yield Path(d)


@pytest.fixture()
def test_db_path() -> Generator[Path, None, None]:
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    yield Path(path)
    for suffix in ("", "-wal", "-shm"):
        try:
            Path(f"{path}{suffix}").unlink(missing_ok=True)
        except OSError:
            pass


@pytest.fixture()
def test_settings(test_db_path: Path, tmp_upload_dir: Path) -> Settings:
    database_url = os.environ.get("TEST_DATABASE_URL") or f"sqlite:///{test_db_path.as_posix()}"
    return Settings(
        environment="testing",
        debug=False,
        database_url=database_url,
        redis_enabled=False,
        redis_url=None,
        secret_key="test-secret-key-with-sufficient-entropy-for-jwt-signing",
        cookie_secure=False,
        argon2_time_cost=1,
        argon2_memory_cost=16384,
        argon2_parallelism=1,
        rate_limit_enabled=True,
        rate_limit_auth_per_minute=50,
        rate_limit_api_per_minute=500,
        max_failed_login_attempts=4,
        lockout_minutes=15,
        google_client_id=None,
        smtp_host=None,
        upload_dir=str(tmp_upload_dir),
        frontend_url="http://localhost:3000",
        allowed_origins="http://localhost:3000,http://testserver",
    )


@pytest.fixture()
def client(test_settings: Settings) -> Generator[TestClient, None, None]:
    TEST_OUTBOX.clear()
    configure_cache(test_settings)
    get_rate_limiter().reset()

    init_database(test_settings)
    from app.core.database import get_engine

    engine = get_engine()
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    app = create_app(test_settings)
    with TestClient(app, base_url="http://localhost:3000") as c:
        yield c

    Base.metadata.drop_all(bind=engine)
    engine.dispose()
    TEST_OUTBOX.clear()


def get_csrf_headers(client: TestClient) -> dict[str, str]:
    resp = client.get("/api/v1/auth/csrf")
    assert resp.status_code == 200
    token = resp.json()["csrf_token"]
    return {"X-CSRF-Token": token}


def register_user(
    client: TestClient,
    *,
    email: str = "alex@example.com",
    password: str = "StrongPass!2026",
    full_name: str = "Alex Morgan",
) -> dict:
    headers = get_csrf_headers(client)
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": full_name,
            "email": email,
            "password": password,
            "confirm_password": password,
            "accept_terms": True,
        },
        headers=headers,
    )
    assert resp.status_code == 201, resp.text
    return resp.json()


def make_second_client(test_settings: Settings) -> TestClient:
    """Create a separate cookie jar client sharing the same active database."""
    app = create_app(test_settings)
    return TestClient(app, base_url="http://localhost:3000")
