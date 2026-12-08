from pathlib import Path

from sqlalchemy import MetaData, create_engine, event, inspect
from sqlalchemy.orm import sessionmaker

from .models import Base
from .settings import settings

DATABASE_URL = settings().database_url
engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False}
    if DATABASE_URL.startswith("sqlite")
    else {},
    pool_pre_ping=True,
    hide_parameters=True,
)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)

if engine.dialect.name == "sqlite":

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(connection, _):
        connection.execute("PRAGMA foreign_keys=ON")


def init_db() -> None:
    if engine.dialect.name != "sqlite":
        return
    if engine.url.database in (None, "", ":memory:"):
        Base.metadata.create_all(engine)
        return
    from alembic import command
    from alembic.config import Config

    root = Path(__file__).resolve().parents[1]
    config = Config(str(root / "alembic.ini"))
    config.set_main_option("script_location", str(root / "migrations"))
    # Earlier SQLite development databases were created outside Alembic.
    # Stamp only after comparing the actual schema to the frozen initial revision.
    inspector = inspect(engine)
    if not inspector.has_table("alembic_version") and inspector.has_table("users"):
        from importlib import import_module

        from alembic.autogenerate import compare_metadata
        from alembic.migration import MigrationContext
        from alembic.operations import Operations

        baseline = MetaData()
        scratch = create_engine("sqlite://")
        with scratch.begin() as conn:
            with Operations.context(MigrationContext.configure(conn)):
                import_module(
                    "migrations.versions.e7bb66649cea_initial_schema"
                ).upgrade()
            baseline.reflect(conn)
        scratch.dispose()
        with engine.connect() as existing:
            differences = compare_metadata(
                MigrationContext.configure(existing), baseline
            )
        if differences:
            raise RuntimeError(
                "Unversioned SQLite schema differs from the initial revision; back up the database and inspect its schema before migration"
            )
        command.stamp(config, "e7bb66649cea")
    command.upgrade(config, "head")
