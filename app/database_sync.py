from contextlib import contextmanager

from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.config import get_settings

_sync_engine = None
_SyncSessionLocal = None


def _ensure_sync_engine() -> None:
    global _sync_engine, _SyncSessionLocal
    if _sync_engine is None:
        settings = get_settings()
        _sync_engine = create_engine(
            settings.resolved_sync_database_url,
            pool_pre_ping=True,
        )
        _SyncSessionLocal = sessionmaker(
            bind=_sync_engine,
            autoflush=False,
            autocommit=False,
            expire_on_commit=False,
        )


@contextmanager
def sync_session_scope() -> Session:
    _ensure_sync_engine()
    assert _SyncSessionLocal is not None
    session = _SyncSessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
