import os
from pathlib import Path
from tempfile import TemporaryDirectory

from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, select

from app.models import Department
from app.settings import settings


def test_legacy_stamped_empty_database(monkeypatch):
    original = os.environ["DATABASE_URL"]
    with TemporaryDirectory() as temp:
        url = "sqlite:///" + (Path(temp) / "stamped.db").as_posix()
        monkeypatch.setenv("DATABASE_URL", url)
        settings.cache_clear()
        try:
            cfg = Config("alembic.ini")
            command.stamp(cfg, "e7bb66649cea")
            command.upgrade(cfg, "head")
            command.check(cfg)
            engine = create_engine(url)
            with engine.connect() as connection:
                assert "complaint_feedback" in inspect(connection).get_table_names()
                assert len(connection.scalars(select(Department.name)).all()) == 8
            engine.dispose()
        finally:
            monkeypatch.setenv("DATABASE_URL", original)
            settings.cache_clear()
