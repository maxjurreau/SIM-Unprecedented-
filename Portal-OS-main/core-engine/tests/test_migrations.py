"""Integration tests for Alembic migration tracking and rollback."""

from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text


@pytest.fixture
def migration_config(tmp_path: Path) -> Config:
    """Use a temporary SQLite database to exercise migration commands."""
    database_path = tmp_path / "migration-test.sqlite"
    config_path = Path(__file__).resolve().parents[1] / "alembic.ini"
    config = Config(str(config_path))
    config.set_main_option("sqlalchemy.url", f"sqlite:///{database_path}")
    return config


@pytest.mark.integration
def test_baseline_upgrade_records_revision(migration_config: Config):
    command.upgrade(migration_config, "head")

    engine = create_engine(migration_config.get_main_option("sqlalchemy.url"))
    try:
        inspector = inspect(engine)
        assert "alembic_version" in inspector.get_table_names()
        with engine.connect() as connection:
            version = connection.execute(
                text("SELECT version_num FROM alembic_version")
            ).scalar_one()
        assert version == "0001_baseline"
    finally:
        engine.dispose()


@pytest.mark.integration
def test_baseline_downgrade_removes_version_tracking(migration_config: Config):
    command.upgrade(migration_config, "head")
    command.downgrade(migration_config, "base")

    engine = create_engine(migration_config.get_main_option("sqlalchemy.url"))
    try:
        assert "alembic_version" not in inspect(engine).get_table_names()
    finally:
        engine.dispose()
