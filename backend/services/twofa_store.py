"""
Redis-backed 2FA code store with in-memory fallback.
Replaces in-memory dicts for 2FA codes across admin and vendor login flows.
"""
import json
import logging
from datetime import datetime, timezone, timedelta

logger = logging.getLogger(__name__)

_redis_client = None
_redis_available = None
_memory_store: dict[str, dict] = {}

TTL_SECONDS = 300  # 5 minutes


def _get_redis():
    global _redis_client, _redis_available
    if _redis_available is False:
        return None
    if _redis_client is not None:
        return _redis_client
    try:
        import redis
        from config import settings
        _redis_client = redis.Redis.from_url(
            settings.REDIS_URL,
            decode_responses=True,
            socket_connect_timeout=2,
            socket_timeout=2,
        )
        _redis_client.ping()
        _redis_available = True
        return _redis_client
    except Exception as e:
        _redis_available = False
        logger.warning(f"2FA store: Redis unavailable ({e}), using in-memory fallback")
        return None


def store_2fa_code(prefix: str, username: str, code: str, email: str) -> None:
    """Store a 2FA code. prefix is 'admin' or 'vendor'."""
    key = f"2fa:{prefix}:{username}"
    data = {
        "code": code,
        "email": email,
        "expires_at": (datetime.utcnow() + timedelta(seconds=TTL_SECONDS)).isoformat(),
    }
    client = _get_redis()
    if client:
        try:
            client.setex(key, TTL_SECONDS, json.dumps(data))
            return
        except Exception as e:
            logger.warning(f"2FA store Redis write error: {e}")
    # Fallback
    _memory_store[key] = data


def get_2fa_code(prefix: str, username: str) -> dict | None:
    """Retrieve stored 2FA data. Returns dict with 'code', 'email', 'expires_at' or None."""
    key = f"2fa:{prefix}:{username}"
    client = _get_redis()
    if client:
        try:
            raw = client.get(key)
            if raw:
                return json.loads(raw)
            return None
        except Exception as e:
            logger.warning(f"2FA store Redis read error: {e}")
    # Fallback
    return _memory_store.get(key)


def delete_2fa_code(prefix: str, username: str) -> None:
    """Remove a stored 2FA code."""
    key = f"2fa:{prefix}:{username}"
    client = _get_redis()
    if client:
        try:
            client.delete(key)
        except Exception as e:
            logger.warning(f"2FA store Redis delete error: {e}")
    _memory_store.pop(key, None)


def is_expired(stored: dict) -> bool:
    """Check if a stored 2FA entry is expired."""
    expires_at_str = stored.get("expires_at", "")
    try:
        expires_at = datetime.fromisoformat(expires_at_str)
        return datetime.utcnow() > expires_at
    except (ValueError, TypeError):
        return True
