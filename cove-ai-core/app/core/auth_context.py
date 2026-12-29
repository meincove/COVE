"""
The AI core's front door.

Only our own servers may call it. They prove that with SERVICE_KEY, and the frontend
server has already checked who the shopper is. Requests it relays for a visitor carry
X-Client-IP and count towards the limits; the AI core's calls to itself do not.
"""
import hmac
import logging
import os
import time
from contextvars import ContextVar
from typing import Dict, Optional

from starlette.responses import JSONResponse

from app.core.redis_client import get_redis_client

log = logging.getLogger("cove.auth")

SERVICE_KEY = os.getenv("SERVICE_KEY", "")
REQUESTS_PER_MINUTE = int(os.getenv("AI_REQUESTS_PER_MINUTE", "20"))
REQUESTS_PER_DAY = int(os.getenv("AI_REQUESTS_PER_DAY", "500"))

_authorization: ContextVar[str] = ContextVar("shopper_authorization", default="")
_counts: Dict[str, int] = {}


def over_limit(name: str, limit: int, seconds: int) -> bool:
    """Count one use of `name` in the current window. True once it is above `limit`."""
    window = int(time.time() // seconds)
    key = f"limit:{name}:{window}"
    client = get_redis_client()
    if client:
        try:
            used = client.incr(key)
            if used == 1:
                client.expire(key, seconds)
            return used > limit
        except Exception as e:
            log.warning("Redis unavailable for limits, counting in memory: %s", e)
    # shortcut: counts per process and forgets on restart, fine for one worker; use Redis beyond that.
    for old in [k for k in _counts if k.startswith(f"limit:{name}:") and k != key]:
        del _counts[old]
    _counts[key] = _counts.get(key, 0) + 1
    return _counts[key] > limit


def _refusal(scope, headers) -> Optional[JSONResponse]:
    key = headers.get(b"x-service-key", b"")
    if not SERVICE_KEY or not hmac.compare_digest(key, SERVICE_KEY.encode()):
        return JSONResponse({"detail": "This API only accepts Cove's own servers."}, 401)
    visitor = headers.get(b"x-client-ip", b"").decode("latin-1")
    if visitor and scope["method"] == "POST":
        if over_limit(f"minute:{visitor}", REQUESTS_PER_MINUTE, 60):
            return JSONResponse({"detail": "Too many messages. Please wait a minute."}, 429)
        if over_limit("day", REQUESTS_PER_DAY, 86400):
            return JSONResponse({"detail": "The demo has reached its limit for today. Please come back tomorrow."}, 429)
    return None


class FrontDoorMiddleware:
    """Plain ASGI middleware, so the shopper's token also reaches streaming responses."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        headers = dict(scope["headers"])
        if scope["path"] not in ("/health", "/healthz") and not scope["path"].startswith("/static/"):
            refusal = _refusal(scope, headers)
            if refusal:
                return await refusal(scope, receive, send)
        value = headers.get(b"authorization", b"").decode("latin-1")
        reset = _authorization.set(value if value.lower().startswith("bearer ") else "")
        try:
            await self.app(scope, receive, send)
        finally:
            _authorization.reset(reset)


def shopper_auth_headers() -> Dict[str, str]:
    """The shopper's own token. Django verifies it before showing orders or starting a checkout."""
    value = _authorization.get()
    return {"Authorization": value} if value else {}


def service_headers() -> Dict[str, str]:
    """For calls to Django about a shopper's cart, profile or history, and to the AI core itself."""
    return {"X-Service-Key": SERVICE_KEY}
