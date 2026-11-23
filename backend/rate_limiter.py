"""
Rate Limiting Middleware for ITSM Portal
Prevents brute force attacks on authentication endpoints.
Uses Redis for distributed rate limiting across multiple workers.
Falls back to in-memory storage if Redis is unavailable.

Implementation note (2026-08-14): Use pure-ASGI middleware instead of
``starlette.middleware.base.BaseHTTPMiddleware``. With BaseHTTPMiddleware, an
``HTTPException`` raised from ``dispatch()`` is consumed by the framework's own
exception middleware and surfaced to the client as ``500 Internal Server Error``
rather than the intended status (e.g. ``429``). This is a long-standing bug — see
https://github.com/encode/starlette/issues/1715 and FastAPI #2849. The pure-ASGI
form below routes the 429 through Starlette's normal exception pipeline so the
client sees the correct status code and the ``Retry-After`` header reaches the
browser, which lets the frontend back off instead of looping into a 500 storm.
"""

from fastapi import Request, HTTPException, status
from starlette.responses import JSONResponse, Response  # noqa: F401  (Response used implicitly by callers of JSONResponse internals on older starlette versions - safe to keep for compat if you switch back to BaseHTTPMiddleware later.)
from datetime import datetime, timezone
import logging

logger = logging.getLogger(__name__)

# Redis client - initialized lazily
_redis_client = None
_redis_available = None


def _get_redis_client():
    """Get or create Redis client (lazy initialization)"""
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
        logger.info("Rate limiter: Using Redis backend")
        return _redis_client
    except Exception as e:
        _redis_available = False
        logger.warning(f"Rate limiter: Redis unavailable ({e}), falling back to in-memory")
        return None


class RateLimiter:
    """Rate limiter using Redis with in-memory fallback"""

    def __init__(self):
        # In-memory fallback
        self._mem_requests: dict[str, list[float]] = {}

    def is_allowed(self, key: str, max_requests: int, window_seconds: int = 60) -> tuple[bool, int]:
        """Check if request is allowed based on rate limit."""
        client = _get_redis_client()
        if client:
            return self._check_redis(client, key, max_requests, window_seconds)
        return self._check_memory(key, max_requests, window_seconds)

    def _check_redis(self, client, key: str, max_requests: int, window_seconds: int) -> tuple[bool, int]:
        """Redis-based sliding window rate check"""
        try:
            now = datetime.utcnow().timestamp()
            window_start = now - window_seconds
            pipe = client.pipeline(transaction=True)
            # Remove old entries outside the window
            pipe.zremrangebyscore(key, '-inf', window_start)
            # Count current entries
            pipe.zcard(key)
            # Add current request (score = timestamp, member = unique timestamp)
            pipe.zadd(key, {str(now): now})
            # Set expiry on the key
            pipe.expire(key, window_seconds + 1)
            results = pipe.execute()
            current_count = results[1]

            if current_count >= max_requests:
                # Get oldest entry to calculate retry-after
                oldest = client.zrange(key, 0, 0, withscores=True)
                if oldest:
                    oldest_time = oldest[0][1]
                    retry_after = int(oldest_time + window_seconds - now)
                    return False, max(1, retry_after)
                return False, window_seconds
            return True, 0
        except Exception as e:
            logger.warning(f"Rate limiter Redis error: {e}")
            return True, 0  # Allow on error

    def _check_memory(self, key: str, max_requests: int, window_seconds: int) -> tuple[bool, int]:
        """In-memory fallback rate check"""
        import threading
        if not hasattr(self, '_lock'):
            self._lock = threading.Lock()

        now = datetime.utcnow().timestamp()
        window_start = now - window_seconds

        with self._lock:
            if key not in self._mem_requests:
                self._mem_requests[key] = []
            self._mem_requests[key] = [t for t in self._mem_requests[key] if t > window_start]
            current_count = len(self._mem_requests[key])

            if current_count >= max_requests:
                oldest = min(self._mem_requests[key]) if self._mem_requests[key] else now
                retry_after = int(oldest + window_seconds - now)
                return False, max(1, retry_after)

            self._mem_requests[key].append(now)
            return True, 0

    def get_remaining(self, key: str, max_requests: int, window_seconds: int = 60) -> int:
        """Get remaining requests for a key"""
        client = _get_redis_client()
        if client:
            try:
                now = datetime.utcnow().timestamp()
                window_start = now - window_seconds
                client.zremrangebyscore(key, '-inf', window_start)
                count = client.zcard(key)
                return max(0, max_requests - count)
            except Exception:
                pass
        # In-memory fallback
        now = datetime.utcnow().timestamp()
        window_start = now - window_seconds
        entries = [t for t in self._mem_requests.get(key, []) if t > window_start]
        return max(0, max_requests - len(entries))


# Global rate limiter instance
rate_limiter = RateLimiter()

# Rate limit configurations
# SECURITY POLICY: Authentication endpoints are limited to 5 attempts per 15
# minutes (per IP). This applies a hard ceiling against brute-force attacks
# while still being forgiving to legitimate users with a few typos.
RATE_LIMITS = {
    # Authentication endpoints - 5 attempts per 15 minutes (900s) per IP
    "/api/auth/login":               {"max_requests": 5, "window_seconds": 900},
    "/api/auth/admin-login":         {"max_requests": 5, "window_seconds": 900},
    "/api/auth/admin-login-v2":      {"max_requests": 5, "window_seconds": 900},
    "/api/auth/vendor-login":        {"max_requests": 5, "window_seconds": 900},
    "/api/auth/entra-login":         {"max_requests": 5, "window_seconds": 900},
    "/api/auth/entra-link":          {"max_requests": 5, "window_seconds": 900},
    "/api/auth/password-reset/request":   {"max_requests": 3, "window_seconds": 900},
    "/api/auth/password-reset/complete":  {"max_requests": 5, "window_seconds": 900},
    "/api/auth/2fa/send":            {"max_requests": 3, "window_seconds": 900},
    "/api/auth/2fa/verify":          {"max_requests": 5, "window_seconds": 900},
    "/api/auth/refresh":             {"max_requests": 10, "window_seconds": 900},

    # Profile / password change — A10 fix (Gap #7)
    # Was previously unprotected; brute-force and email-trigger abuse possible.
    "/api/users/change-password":    {"max_requests": 5, "window_seconds": 900},
    "/api/auth/2fa/resend":          {"max_requests": 3, "window_seconds": 900},

    # Other sensitive write endpoints - moderate limits
    "/api/vendor-tickets/delegate":  {"max_requests": 10, "window_seconds": 60},
    "/api/tickets":                  {"max_requests": 30, "window_seconds": 60},
    "/api/ai/chat":                  {"max_requests": 30, "window_seconds": 60},

    # General default cap applied to every endpoint via middleware
    "default": {"max_requests": 100, "window_seconds": 60}
}


class RateLimitMiddleware:
    """
    Pure-ASGI rate-limiting middleware.

    IMPORTANT: ``starlette.middleware.base.BaseHTTPMiddleware`` does NOT
    propagate ``HTTPException`` raised from ``dispatch()`` correctly — Starlette
    wraps the call site in a custom task group, catches the exception as an
    "unhandled server error", and responds with ``500 Internal Server Error``.
    That bug is what caused every blocked request to surface as a 500 on
    ``/api/auth/entra-login`` and friends (see GitHub issues encode/starlette#1715
    and tiangolo/fastapi#2849).

    The pure-ASGI form below reads the request, evaluates the rate-limit
    policy, and either:
      1. Builds a 429 JSONResponse with ``Retry-After`` and sends it down the
         ASGI ``send`` channel directly — this routes the 429 through Starlette
         normally, no exception propagation needed.
      2. Otherwise calls the downstream app, then patches the response headers
         with the rate-limit metadata.

    All instance methods (``_get_client_ip``, ``_get_rate_config``,
    ``_is_auth_endpoint``) are unchanged from the old BaseHTTPMiddleware form
    — only the ASGI surface changed.
    """

    # Paths that are exempt from rate limiting (probes, health checks, static)
    _EXEMPT_PREFIXES: tuple[str, ...] = (
        "/health",
        "/healthz",
        "/ready",
        "/metrics",
        "/static/",
        "/favicon.ico",
        "/robots.txt",
    )

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            # lifespan, websocket — let downstream handle them
            await self.app(scope, receive, send)
            return

        request = Request(scope, receive)
        path = request.url.path
        client_ip = self._get_client_ip(request)

        # Skip exempt paths
        if any(path.startswith(prefix) for prefix in self._EXEMPT_PREFIXES):
            await self.app(scope, receive, send)
            return

        rate_config = self._get_rate_config(path) or RATE_LIMITS["default"]

        if self._is_auth_endpoint(path):
            key = f"ratelimit:auth:{client_ip}"
        else:
            key = f"ratelimit:{client_ip}:{path}"

        is_allowed, retry_after = rate_limiter.is_allowed(
            key,
            rate_config["max_requests"],
            rate_config["window_seconds"],
        )

        if not is_allowed:
            logger.warning(
                f"Rate limit exceeded for {client_ip} on {path} "
                f"(max={rate_config['max_requests']}, "
                f"window={rate_config['window_seconds']}s)"
            )
            # Build the 429 directly — DO NOT raise HTTPException here, that
            # triggers the BaseHTTPMiddleware-style bug we're avoiding.
            response = JSONResponse(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                content={
                    "detail": (
                        f"Prea multe cereri. Incercati din nou in "
                        f"{retry_after} secunde."
                    ),
                },
                headers={"Retry-After": str(retry_after)},
            )
            await response(scope, receive, send)
            return

        # Wrap `send` so we can patch response headers once the app has sent
        # them. We don't want to mutate the response object — ASGI responses
        # are streamed and may not have a headers dict until the first send.
        rate_limit_headers = {
            "X-RateLimit-Limit": str(rate_config["max_requests"]),
            "X-RateLimit-Window": str(rate_config["window_seconds"]),
        }

        async def send_wrapper(message):
            if message["type"] == "http.response.start":
                # Merge our rate-limit headers into the outgoing headers list.
                headers = list(message.get("headers", []))
                for k, v in rate_limit_headers.items():
                    headers.append((k.lower().encode("latin-1"), v.encode("latin-1")))
                message["headers"] = headers
            await send(message)

        await self.app(scope, receive, send_wrapper)

    def _get_client_ip(self, request: Request) -> str:
        """Extract client IP from request.

        MED-API-3: only trust X-Forwarded-For / X-Real-IP when the direct peer is
        a configured trusted proxy. Otherwise an attacker could spoof the header
        to bypass rate limits. Default (empty TRUSTED_PROXIES) = don't trust them.
        """
        direct_peer = request.client.host if request.client else ""
        from config import settings
        trusted = getattr(settings, "TRUSTED_PROXIES", []) or []

        if direct_peer in trusted:
            # Trusted proxy → honor forwarded headers
            forwarded = request.headers.get("X-Forwarded-For")
            if forwarded:
                return forwarded.split(",")[0].strip()
            real_ip = request.headers.get("X-Real-IP")
            if real_ip:
                return real_ip

        # Untrusted peer (or no forwarded header) → use direct client IP
        if request.client:
            return request.client.host
        return "unknown"

        return "unknown"

    def _get_rate_config(self, path: str) -> dict | None:
        """Get rate limit configuration for path"""
        # Exact match for auth endpoints
        if path in RATE_LIMITS:
            return RATE_LIMITS[path]

        # Prefix match for dynamic paths
        for endpoint, config in RATE_LIMITS.items():
            if path.startswith(endpoint) and endpoint != "default":
                return config

        return None

    def _is_auth_endpoint(self, path: str) -> bool:
        """Check if path is an authentication endpoint"""
        auth_prefixes = [
            "/api/auth/login",
            "/api/auth/admin-login",
            "/api/auth/vendor-login",
            "/api/auth/password-reset",
            "/api/auth/2fa",
            "/api/auth/entra-login",
            "/api/auth/entra-link",
            "/api/auth/refresh",
        ]
        return any(path.startswith(prefix) for prefix in auth_prefixes)


def get_rate_limit_headers(request: Request, max_requests: int = 100) -> dict:
    """
    Generate rate limit headers for responses.
    Can be used in individual endpoints for more granular control.
    """
    client_ip = request.client.host if request.client else "unknown"
    path = request.url.path
    key = f"ratelimit:{client_ip}:{path}"

    remaining = rate_limiter.get_remaining(key, max_requests)

    return {
        "X-RateLimit-Limit": str(max_requests),
        "X-RateLimit-Remaining": str(remaining),
        "X-RateLimit-Reset": "60"
    }