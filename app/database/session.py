from typing import AsyncGenerator
from sqlalchemy import text
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    AsyncEngine,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase
from app.config import settings
from app.utils.logger import logger


class Base(DeclarativeBase):
    """Base declarative class for all SQLAlchemy ORM models."""
    pass


# Create global async SQLAlchemy engine
engine: AsyncEngine = create_async_engine(
    settings.async_database_url,
    echo=settings.DEBUG,
    future=True,
    pool_pre_ping=True,
    pool_size=10,
    max_overflow=20,
)

# Async session factory
AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
    autocommit=False,
)


async def get_async_session() -> AsyncGenerator[AsyncSession, None]:
    """
    FastAPI dependency injection provider for AsyncSession.
    Ensures session cleanup on request completion.
    """
    async with AsyncSessionLocal() as session:
        try:
            yield session
        except Exception as e:
            await session.rollback()
            logger.error(f"Database session rollback triggered due to exception: {e}")
            raise e
        finally:
            await session.close()


async def init_db() -> None:
    """
    Initializes PostgreSQL database extension pgvector and creates tables.
    Should be invoked on application startup.
    """
    logger.info("Initializing database and pgvector extension...")
    try:
        async with engine.begin() as conn:
            # Enable pgvector extension if not present
            await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector;"))
            # Create tables if not exist
            await conn.run_sync(Base.metadata.create_all)
        logger.info("Database initialization completed successfully.")
    except Exception as e:
        logger.error(f"Error during database initialization: {e}", exc_info=True)
        raise e
