"""
Initialize database schema using SQLAlchemy directly (works with SQLite and PostgreSQL).
Faster than Alembic for local development.
"""
import asyncio
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


async def create_tables():
    from app.database.base import Base, _get_session_factory
    # Import all models to register them with Base.metadata
    import app.models  # noqa

    factory = _get_session_factory()
    engine = factory.kw["bind"] if hasattr(factory, "kw") else None

    # Get the engine from the session factory
    from app.database.base import _engine
    if _engine is None:
        _get_session_factory()  # initialize
    from app.database.base import _engine

    async with _engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    print("OK: Database tables created")


if __name__ == "__main__":
    asyncio.run(create_tables())
