"""The assistant must use the shopper's own token, never an identity claimed in the chat request."""
import asyncio

import pytest
from fastapi import FastAPI
from fastapi.responses import StreamingResponse
from fastapi.testclient import TestClient

from app.core import auth_context
from app.core.auth_context import FrontDoorMiddleware
from app.cove_ai_tools import emails, orders


@pytest.fixture
def django(monkeypatch):
    calls = []

    class Fake:
        async def get(self, url, params=None, headers=None):
            calls.append({"url": url, "params": params, "headers": headers})
            return []

        async def post(self, url, json_data, headers=None):
            calls.append({"url": url, "params": json_data, "headers": headers})
            return {"data": {}}

    monkeypatch.setattr(orders, "get_http_client", Fake)
    monkeypatch.setattr(emails, "get_http_client", Fake)
    return calls


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(auth_context, "SERVICE_KEY", "k")
    app = FastAPI()
    app.add_middleware(FrontDoorMiddleware)
    claim = {"clerkUserId": "user_victim", "email": "victim@example.com", "limit": 5}

    @app.get("/orders")
    async def plain():
        return await orders.order_get_status(claim)

    @app.get("/stream")
    async def stream():
        async def body():
            await asyncio.sleep(0)
            # the real stream runs the agent in its own task
            yield str(await asyncio.create_task(orders.order_get_status(claim)))
        return StreamingResponse(body())

    @app.get("/email")
    async def email():
        return await emails.email_send_order_confirmation({"orderId": 7})

    return TestClient(app, headers={"X-Service-Key": "k"})


@pytest.mark.parametrize("path", ["/orders", "/stream"])
def test_token_is_forwarded_and_claimed_identity_is_dropped(client, django, path):
    client.get(path, headers={"Authorization": "Bearer ada-token"})
    assert django[0]["headers"] == {"Authorization": "Bearer ada-token"}
    assert django[0]["params"] == {"limit": 5}


def test_without_a_token_django_is_not_asked(client, django):
    client.get("/orders", headers={"Authorization": "Bearer ada-token"})
    django.clear()
    assert "sign in" in client.get("/orders").json()["error"]
    assert django == []


def test_receipt_uses_the_token_and_the_route_django_serves(client, django):
    client.get("/email", headers={"Authorization": "Bearer ada-token"})
    assert django[0]["headers"] == {"Authorization": "Bearer ada-token"}
    assert django[0]["url"].endswith("/api/send-receipt/")
