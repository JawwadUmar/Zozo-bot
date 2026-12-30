from collections.abc import Generator
from pathlib import Path

from sqlalchemy import Engine, create_engine, event
from sqlalchemy.engine import make_url
from sqlalchemy.orm import Session, sessionmaker

from app.config.settings import get_settings

_engine: Engine | None = None
_session_factory: sessionmaker[Session] | None = None


def _configure_sqlite_engine(engine: Engine) -> None:
    @event.listens_for(engine, "connect")
    def _set_sqlite_pragmas(dbapi_connection, _connection_record) -> None:
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA busy_timeout=15000")
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


def _prepare_sqlite_dir(database_url: str) -> None:
    parsed = make_url(database_url)
    db_name = parsed.database or ""
    if db_name and db_name != ":memory:":
        Path(db_name).expanduser().resolve().parent.mkdir(parents=True, exist_ok=True)


def get_engine(database_url: str | None = None) -> Engine:
    """Return a cached SQLAlchemy engine configured for SQLite (default) or MySQL."""
    global _engine, _session_factory
    if database_url is not None:
        if database_url.startswith("sqlite"):
            _prepare_sqlite_dir(database_url)
            eng = create_engine(
                database_url,
                connect_args={"check_same_thread": False, "timeout": 30},
                future=True,
            )
            _configure_sqlite_engine(eng)
            return eng
        return create_engine(
            database_url,
            pool_pre_ping=True,
            pool_recycle=1800,
            future=True,
        )

    if _engine is None:
        url = get_settings().database_url
        if url.startswith("sqlite"):
            _prepare_sqlite_dir(url)
            _engine = create_engine(
                url,
                connect_args={"check_same_thread": False, "timeout": 30},
                future=True,
            )
            _configure_sqlite_engine(_engine)
        else:
            _engine = create_engine(
                url,
                pool_pre_ping=True,
                pool_recycle=1800,
                future=True,
            )
        _session_factory = sessionmaker(
            bind=_engine,
            autoflush=False,
            autocommit=False,
            expire_on_commit=False,
        )
    return _engine


def get_session_factory() -> sessionmaker[Session]:
    """Return the cached sessionmaker, initializing the engine if needed."""
    global _session_factory
    if _session_factory is None:
        get_engine()
    assert _session_factory is not None
    return _session_factory


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a scoped SQLAlchemy session."""
    factory = get_session_factory()
    db = factory()
    try:
        yield db
    finally:
        db.close()


def reset_engine() -> None:
    """Dispose the cached engine (used in tests or after DATABASE_URL reload)."""
    global _engine, _session_factory
    if _engine is not None:
        _engine.dispose()
    _engine = None
    _session_factory = None
