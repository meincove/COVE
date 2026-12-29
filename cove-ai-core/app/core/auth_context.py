"""
Carries the shopper's own sign-in token from the incoming request to calls to Django.

The AI core never decides who the shopper is. It passes the token on and Django
verifies it, so asking the assistant about someone else's orders gets nothing.
"""
from contextvars import ContextVar
from typing import Dict

_authorization: ContextVar[str] = ContextVar("shopper_authorization", default="")


class ShopperTokenMiddleware:
    """Plain ASGI middleware, so the value also reaches streaming responses."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        value = dict(scope["headers"]).get(b"authorization", b"").decode("latin-1")
        reset = _authorization.set(value if value.lower().startswith("bearer ") else "")
        try:
            await self.app(scope, receive, send)
        finally:
            _authorization.reset(reset)


def shopper_auth_headers() -> Dict[str, str]:
    value = _authorization.get()
    return {"Authorization": value} if value else {}
