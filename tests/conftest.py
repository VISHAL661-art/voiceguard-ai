"""Shared Pytest fixtures using isolated SQLite databases per test session/function."""

from __future__ import annotations

from pathlib import Path
from typing import Generator

import pytest
from fastapi.testclient import TestClient

from src.backend.core.config import Settings
from src.backend.database.init_db import create_tables, seed_default_policies
from src.backend.database.session import get_session_factory, init_engine
from src.backend.main import create_app


@pytest.fixture()
def test_settings(tmp_path: Path) -> Settings:
    db_file = tmp_path / "test_voiceguard.db"
    return Settings(
        database_url=f"sqlite:///{db_file}",
        gemini_api_key="",
        evaluation_mode="mock",
        auto_seed_policies=True,
        auto_seed_sample_data=False,
        rate_limit_per_minute=10000,
    )


@pytest.fixture()
def db_session(test_settings: Settings) -> Generator:
    init_engine(test_settings.database_url)
    create_tables()
    factory = get_session_factory()
    with factory() as session:
        seed_default_policies(session)
        yield session


@pytest.fixture()
def client(test_settings: Settings) -> Generator[TestClient, None, None]:
    app = create_app(settings_override=test_settings, run_init_db=True)
    with TestClient(app) as test_client:
        yield test_client
