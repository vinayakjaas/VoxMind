"""
Chordy - Database Session Management
Supports both PostgreSQL (production) and SQLite (development/testing).
Auto-selects based on DATABASE_URL configuration.
"""

import logging
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


def _get_async_database_url() -> str:
    """
    Build the correct async driver URL.
    PostgreSQL → postgresql+asyncpg://...
    SQLite     → sqlite+aiosqlite://...
    """
    url = settings.database_url

    # Already has async driver prefix
    if "+asyncpg" in url or "+aiosqlite" in url:
        return url

    # Add async driver
    if url.startswith("postgresql://"):
        return url.replace("postgresql://", "postgresql+asyncpg://", 1)
    if url.startswith("postgres://"):
        return url.replace("postgres://", "postgresql+asyncpg://", 1)
    if url.startswith("sqlite:///"):
        return url.replace("sqlite:///", "sqlite+aiosqlite:///", 1)

    return url


def _build_engine_kwargs(url: str) -> dict:
    """Build engine kwargs appropriate for the database backend."""
    if "sqlite" in url:
        # SQLite doesn't support connection pooling args
        return {
            "echo": settings.debug,
            "connect_args": {"check_same_thread": False},
        }
    else:
        # PostgreSQL
        return {
            "echo": settings.debug,
            "pool_size": 5,
            "max_overflow": 10,
            "pool_pre_ping": True,
        }


_db_url = _get_async_database_url()
_engine_kwargs = _build_engine_kwargs(_db_url)

logger.debug(f"Database URL driver: {_db_url.split('@')[-1] if '@' in _db_url else _db_url}")

# Async engine
engine = create_async_engine(_db_url, **_engine_kwargs)

# Session factory
async_session_factory = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


class Base(DeclarativeBase):
    """SQLAlchemy declarative base."""
    pass


async def get_db() -> AsyncSession:
    """FastAPI dependency — yields an async database session."""
    async with async_session_factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


async def init_db():
    """Create all database tables."""
    # Import all models so they're registered with Base
    import models.database  # noqa: F401

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    logger.info("Database tables created/verified")


async def close_db():
    """Dispose the engine connection pool."""
    await engine.dispose()
