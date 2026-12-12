"""
TimeStamps Backend - Redis Client
Redis Connection für persistentes Rate-Limiting und Caching

WICHTIG: Falls Redis nicht verfügbar, fällt SlowAPI automatisch auf In-Memory zurück
"""
import redis
from redis.exceptions import ConnectionError, TimeoutError
from typing import Optional
import structlog
from app.core.config import settings

logger = structlog.get_logger()


class RedisClient:
    """Redis Client Singleton für persistentes Rate-Limiting"""

    def __init__(self):
        self._redis_client: Optional[redis.Redis] = None
        self._connection_failed = False

    def get_client(self) -> Optional[redis.Redis]:
        """
        Hole Redis Client, erstelle Connection falls noch nicht vorhanden

        Returns:
            Redis client instance oder None wenn Connection fehlschlägt
        """
        if self._connection_failed:
            return None

        if self._redis_client is not None:
            try:
                # Test connection
                self._redis_client.ping()
                return self._redis_client
            except (ConnectionError, TimeoutError):
                logger.warning("redis_connection_lost", message="Redis connection lost, reconnecting...")
                self._redis_client = None

        # Try to create new connection
        try:
            self._redis_client = redis.Redis(
                host=settings.REDIS_HOST,
                port=settings.REDIS_PORT,
                db=settings.REDIS_DB,
                password=settings.REDIS_PASSWORD if settings.REDIS_PASSWORD else None,
                decode_responses=True,
                socket_timeout=5,
                socket_connect_timeout=5,
                retry_on_timeout=True,
                health_check_interval=30,
            )

            # Test connection
            self._redis_client.ping()

            logger.info(
                "redis_connected",
                host=settings.REDIS_HOST,
                port=settings.REDIS_PORT,
                db=settings.REDIS_DB,
            )

            return self._redis_client

        except (ConnectionError, TimeoutError, Exception) as e:
            logger.warning(
                "redis_connection_failed",
                error=str(e),
                message="Falling back to in-memory rate limiting",
            )
            self._connection_failed = True
            return None

    def close(self):
        """Close Redis connection"""
        if self._redis_client is not None:
            try:
                self._redis_client.close()
                logger.info("redis_connection_closed")
            except Exception as e:
                logger.error("redis_close_error", error=str(e))
            finally:
                self._redis_client = None

    def reset_connection_flag(self):
        """Reset connection failed flag (useful for retrying after errors)"""
        self._connection_failed = False


# =============================================================================
# SINGLETON INSTANCE
# =============================================================================

redis_client = RedisClient()


def get_redis_connection() -> Optional[redis.Redis]:
    """
    Dependency injection function for FastAPI

    Returns:
        Redis client oder None (SlowAPI fällt automatisch auf In-Memory zurück)
    """
    return redis_client.get_client()


def get_redis_storage():
    """
    Hole Redis storage für SlowAPI Limiter

    SlowAPI nutzt dies für persistentes Rate-Limiting über mehrere Worker/Instanzen

    Returns:
        Redis connection string oder None (In-Memory fallback)
    """
    client = redis_client.get_client()

    if client is None:
        logger.info("rate_limiting_mode", mode="in-memory")
        return None

    # Return Redis connection string for SlowAPI
    connection_string = f"redis://:{settings.REDIS_PASSWORD}@{settings.REDIS_HOST}:{settings.REDIS_PORT}/{settings.REDIS_DB}"

    if not settings.REDIS_PASSWORD:
        connection_string = f"redis://{settings.REDIS_HOST}:{settings.REDIS_PORT}/{settings.REDIS_DB}"

    logger.info("rate_limiting_mode", mode="redis-persistent")
    return connection_string


# =============================================================================
# HEALTH CHECK
# =============================================================================


def check_redis_health() -> dict:
    """
    Prüfe Redis Health Status

    Returns:
        Dict mit status, latency, info
    """
    client = redis_client.get_client()

    if client is None:
        return {
            "status": "unavailable",
            "mode": "in-memory-fallback",
            "message": "Redis not available, using in-memory rate limiting",
        }

    try:
        # Measure latency
        import time

        start = time.time()
        client.ping()
        latency_ms = (time.time() - start) * 1000

        # Get Redis info
        info = client.info()

        return {
            "status": "healthy",
            "mode": "redis-persistent",
            "latency_ms": round(latency_ms, 2),
            "connected_clients": info.get("connected_clients"),
            "used_memory_human": info.get("used_memory_human"),
            "redis_version": info.get("redis_version"),
        }

    except Exception as e:
        logger.error("redis_health_check_failed", error=str(e))
        return {
            "status": "error",
            "mode": "in-memory-fallback",
            "error": str(e),
        }
