"""
TimeStamps Backend - Database Configuration
Handles SQLAlchemy 2.0 setup, connection pooling, and session management
"""
from typing import AsyncGenerator
from sqlalchemy.ext.asyncio import (
    create_async_engine,
    AsyncSession,
    async_sessionmaker,
    AsyncEngine
)
from sqlalchemy.orm import declarative_base
from sqlalchemy.pool import NullPool
from sqlalchemy import text
import structlog
from starlette.requests import Request

from app.core.config import settings
from app.db.tenant_binding import bind_tenant_per_transaction

logger = structlog.get_logger()

# =============================================================================
# BASE MODEL
# =============================================================================
Base = declarative_base()

# =============================================================================
# DATABASE ENGINE & SESSION
# =============================================================================

# Global engine instance (initialized in startup)
_engine: AsyncEngine | None = None
_async_session_factory: async_sessionmaker[AsyncSession] | None = None


def get_database_url() -> str:
    """
    Convert DATABASE_URL to async format (postgresql+asyncpg://)
    """
    url = settings.DATABASE_URL

    # Convert postgres:// to postgresql://
    if url.startswith("postgres://"):
        url = url.replace("postgres://", "postgresql://", 1)

    # Convert to async driver
    if url.startswith("postgresql://"):
        url = url.replace("postgresql://", "postgresql+asyncpg://", 1)
    elif not url.startswith("postgresql+asyncpg://"):
        logger.warning("database_url_format_unexpected", url=url)

    return url


async def init_db() -> None:
    """
    Initialize database engine and session factory.
    Called during application startup.
    """
    global _engine, _async_session_factory

    database_url = get_database_url()

    logger.info(
        "initializing_database",
        environment=settings.ENVIRONMENT,
        url_host=database_url.split("@")[1].split("/")[0] if "@" in database_url else "unknown"
    )

    # Use NullPool in production to avoid idle connection leaks across workers
    use_null_pool = settings.ENVIRONMENT == "production"
    engine_kwargs = dict(
        echo=settings.ENVIRONMENT == "development",
        pool_pre_ping=True,
        pool_recycle=3600,
        # bind parameters never end up in an error text or a log: they carry
        # password hashes, reset tokens and personal data
        hide_parameters=True,
        # Keep DB session timestamps (including to_jsonb(NEW) in audit triggers)
        # in UTC regardless of Postgres server/database TimeZone (#296).
        connect_args={"server_settings": {"timezone": "UTC"}},
    )
    if use_null_pool:
        engine_kwargs["poolclass"] = NullPool
    else:
        engine_kwargs["pool_size"] = 20
        engine_kwargs["max_overflow"] = 10

    _engine = create_async_engine(database_url, **engine_kwargs)

    # Create session factory
    _async_session_factory = async_sessionmaker(
        _engine,
        class_=AsyncSession,
        expire_on_commit=False,  # Don't expire objects after commit
        autoflush=False,  # Manual control over flushing
        autocommit=False,  # Manual transaction management
    )

    # Log successful initialization
    logger.info("database_initialized_successfully")


async def close_db() -> None:
    """
    Close database connections.
    Called during application shutdown.
    """
    global _engine

    if _engine:
        logger.info("closing_database_connections")
        await _engine.dispose()
        _engine = None
        logger.info("database_connections_closed")


async def get_db(request: Request) -> AsyncGenerator[AsyncSession, None]:
    """
    Dependency to get database session.

    FastAPI injects the request; the annotation has to stay exactly Request
    (a union such as Request | None is not recognised and breaks the import).

    Usage in FastAPI routes:
        @app.get("/")
        async def route(db: AsyncSession = Depends(get_db)):
            ...

    Yields:
        AsyncSession: Database session
    """
    if _async_session_factory is None:
        raise RuntimeError("Database not initialized. Call init_db() first.")

    async with _async_session_factory() as session:
        if settings.DB_RLS_TENANT_BINDING:
            bind_tenant_per_transaction(session, request.state)
        try:
            yield session
        except Exception as e:
            await session.rollback()
            logger.error("database_session_error", error=str(e))
            raise
        finally:
            await session.close()


async def check_db_connection() -> bool:
    """
    Check if database connection is healthy.
    Used by health check endpoints.

    Returns:
        bool: True if connection is healthy, False otherwise
    """
    try:
        if _engine is None:
            logger.error("database_health_check_failed", reason="engine_not_initialized")
            return False

        async with _engine.connect() as conn:
            # Simple query to test connection
            await conn.execute(text("SELECT 1"))
            return True
    except Exception as e:
        logger.error("database_health_check_failed", error=str(e))
        return False


# =============================================================================
# TRANSACTION CONTEXT MANAGER
# =============================================================================

class TransactionContext:
    """
    Context manager for database transactions.

    Usage:
        async with TransactionContext(db) as tx:
            await tx.execute(...)
            # Automatically commits on success, rolls back on exception
    """

    def __init__(self, session: AsyncSession):
        self.session = session

    async def __aenter__(self) -> AsyncSession:
        await self.session.begin()
        return self.session

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if exc_type is not None:
            await self.session.rollback()
            logger.warning("transaction_rolled_back", error=str(exc_val))
        else:
            await self.session.commit()


# =============================================================================
# UTILITY FUNCTIONS
# =============================================================================

def get_engine() -> AsyncEngine:
    """
    Get the database engine instance.

    Returns:
        AsyncEngine: Database engine

    Raises:
        RuntimeError: If database is not initialized
    """
    if _engine is None:
        raise RuntimeError("Database not initialized. Call init_db() first.")
    return _engine


def get_session_factory() -> async_sessionmaker[AsyncSession]:
    """
    Get the session factory.

    Returns:
        async_sessionmaker: Session factory

    Raises:
        RuntimeError: If database is not initialized
    """
    if _async_session_factory is None:
        raise RuntimeError("Database not initialized. Call init_db() first.")
    return _async_session_factory


# Compatibility alias for tests
def get_db_connection():
    """Deprecated: alias for get_session_factory - returns session maker.

    Returns an async_sessionmaker, NOT an asyncpg-style connection. Callers
    must not use conn.fetch()/fetchrow()/fetchval() on it. New code should use
    get_db() with SQLAlchemy text() queries. Kept only for legacy tests.
    """
    return get_session_factory()
