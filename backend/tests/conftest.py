import os
import tempfile
from pathlib import Path

import pytest

# TEST_DATABASE_URL must point to a disposable database in CI.
_test_dir = tempfile.TemporaryDirectory()
os.environ["DATABASE_URL"] = os.environ.get(
    "TEST_DATABASE_URL", "sqlite:///" + (Path(_test_dir.name) / "suite.db").as_posix()
)
os.environ.update(ENV="test", DEMO_MODE="true", UPLOAD_DIR=_test_dir.name)


@pytest.fixture(autouse=True)
def independent_rate_windows():
    from app.main import windows

    windows.clear()
    yield
    windows.clear()


@pytest.fixture(scope="session", autouse=True)
def setup_database():
    from alembic import command
    from alembic.config import Config

    command.upgrade(Config("alembic.ini"), "head")
