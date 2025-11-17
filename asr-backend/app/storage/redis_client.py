"""
Redis client for session state management and caching.
"""
import json
from typing import Optional, Dict, Any
import redis.asyncio as redis
from ..config import settings
from ..models.session import Session
from ..utils.logger import get_logger

logger = get_logger(__name__)


class RedisClient:
    """
    Async Redis client for managing session state.
    """

    def __init__(self, redis_url: Optional[str] = None):
        """
        Initialize Redis client.

        Args:
            redis_url: Redis connection URL (uses config if not provided)
        """
        self.redis_url = redis_url or settings.redis_url
        self.client: Optional[redis.Redis] = None
        self._connected = False
        logger.info(f"RedisClient initialized with URL: {self._sanitize_url(self.redis_url)}")

    def _sanitize_url(self, url: str) -> str:
        """Remove password from URL for logging."""
        if '@' in url and ':' in url:
            parts = url.split('@')
            return f"{parts[0].split(':')[0]}:****@{parts[1]}"
        return url

    async def connect(self) -> bool:
        """
        Establish connection to Redis.

        Returns:
            True if connected successfully
        """
        if self._connected:
            return True

        try:
            self.client = await redis.from_url(
                self.redis_url,
                encoding="utf-8",
                decode_responses=True,
                max_connections=50
            )

            # Test connection
            await self.client.ping()
            self._connected = True
            logger.info("Successfully connected to Redis")
            return True

        except Exception as e:
            logger.error(f"Failed to connect to Redis: {e}", exc_info=True)
            self._connected = False
            return False

    async def disconnect(self):
        """Close Redis connection."""
        if self.client:
            await self.client.close()
            self._connected = False
            logger.info("Disconnected from Redis")

    async def save_session(self, session: Session) -> bool:
        """
        Save session to Redis with TTL.

        Args:
            session: Session object to save

        Returns:
            True if saved successfully
        """
        if not self._connected:
            await self.connect()

        try:
            key = f"session:{session.session_id}"
            value = session.model_dump_json()

            # Set with TTL
            ttl_seconds = settings.session_ttl_hours * 3600
            await self.client.setex(key, ttl_seconds, value)

            logger.debug(f"Saved session {session.session_id} to Redis")
            return True

        except Exception as e:
            logger.error(f"Error saving session to Redis: {e}", exc_info=True)
            return False

    async def get_session(self, session_id: str) -> Optional[Session]:
        """
        Retrieve session from Redis.

        Args:
            session_id: Session identifier

        Returns:
            Session object or None if not found
        """
        if not self._connected:
            await self.connect()

        try:
            key = f"session:{session_id}"
            value = await self.client.get(key)

            if value:
                session = Session.model_validate_json(value)
                logger.debug(f"Retrieved session {session_id} from Redis")
                return session

            logger.debug(f"Session {session_id} not found in Redis")
            return None

        except Exception as e:
            logger.error(f"Error retrieving session from Redis: {e}", exc_info=True)
            return None

    async def delete_session(self, session_id: str) -> bool:
        """
        Delete session from Redis.

        Args:
            session_id: Session identifier

        Returns:
            True if deleted successfully
        """
        if not self._connected:
            await self.connect()

        try:
            key = f"session:{session_id}"
            result = await self.client.delete(key)
            logger.debug(f"Deleted session {session_id} from Redis")
            return result > 0

        except Exception as e:
            logger.error(f"Error deleting session from Redis: {e}", exc_info=True)
            return False

    async def session_exists(self, session_id: str) -> bool:
        """
        Check if session exists in Redis.

        Args:
            session_id: Session identifier

        Returns:
            True if session exists
        """
        if not self._connected:
            await self.connect()

        try:
            key = f"session:{session_id}"
            exists = await self.client.exists(key)
            return exists > 0

        except Exception as e:
            logger.error(f"Error checking session existence: {e}", exc_info=True)
            return False

    async def extend_session_ttl(self, session_id: str) -> bool:
        """
        Extend session TTL (keep-alive).

        Args:
            session_id: Session identifier

        Returns:
            True if TTL extended successfully
        """
        if not self._connected:
            await self.connect()

        try:
            key = f"session:{session_id}"
            ttl_seconds = settings.session_ttl_hours * 3600
            result = await self.client.expire(key, ttl_seconds)
            return result

        except Exception as e:
            logger.error(f"Error extending session TTL: {e}", exc_info=True)
            return False

    async def get_all_session_ids(self) -> list[str]:
        """
        Get all active session IDs.

        Returns:
            List of session IDs
        """
        if not self._connected:
            await self.connect()

        try:
            keys = await self.client.keys("session:*")
            session_ids = [key.replace("session:", "") for key in keys]
            return session_ids

        except Exception as e:
            logger.error(f"Error retrieving session IDs: {e}", exc_info=True)
            return []

    async def set_cache(self, key: str, value: Any, ttl_seconds: int = 3600) -> bool:
        """
        Set a cache value with TTL.

        Args:
            key: Cache key
            value: Value to cache (will be JSON serialized)
            ttl_seconds: Time to live in seconds

        Returns:
            True if set successfully
        """
        if not self._connected:
            await self.connect()

        try:
            serialized = json.dumps(value)
            await self.client.setex(f"cache:{key}", ttl_seconds, serialized)
            return True

        except Exception as e:
            logger.error(f"Error setting cache: {e}", exc_info=True)
            return False

    async def get_cache(self, key: str) -> Optional[Any]:
        """
        Get a cached value.

        Args:
            key: Cache key

        Returns:
            Cached value or None if not found
        """
        if not self._connected:
            await self.connect()

        try:
            value = await self.client.get(f"cache:{key}")
            if value:
                return json.loads(value)
            return None

        except Exception as e:
            logger.error(f"Error getting cache: {e}", exc_info=True)
            return None

    @property
    def is_connected(self) -> bool:
        """Check if connected to Redis."""
        return self._connected
