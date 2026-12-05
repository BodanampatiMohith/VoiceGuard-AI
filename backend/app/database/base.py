from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase

_engine = None
_session_factory = None


def _get_session_factory():
    """Lazy session factory - engine created on first call, not at import time."""
    global _engine, _session_factory
    if _session_factory is None:
        from app.config import settings
        # SQLite doesn't support pool_size/max_overflow
        if settings.use_sqlite:
            _engine = create_async_engine(
                settings.DATABASE_URL,
                echo=settings.APP_ENV == "development",
                connect_args={"check_same_thread": False},
            )
        else:
            _engine = create_async_engine(
                settings.DATABASE_URL,
                pool_size=settings.DATABASE_POOL_SIZE,
                max_overflow=settings.DATABASE_MAX_OVERFLOW,
                pool_pre_ping=True,
                echo=settings.APP_ENV == "development",
            )
        _session_factory = async_sessionmaker(
            _engine,
            class_=AsyncSession,
            expire_on_commit=False,
            autoflush=False,
            autocommit=False,
        )
    return _session_factory


class Base(DeclarativeBase):
    pass


def AsyncSessionLocal():
    """Factory function that returns a new AsyncSession context manager."""
    return _get_session_factory()()


async def get_db():
    async with _get_session_factory()() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()
