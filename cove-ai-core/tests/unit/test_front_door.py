"""Only our own servers may call the AI core, and visitors are limited."""
import ast
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core import auth_context
from app.main import app

KEY = {"X-Service-Key": "k"}


@pytest.fixture(autouse=True)
def front_door(monkeypatch):
    monkeypatch.setattr(auth_context, "SERVICE_KEY", "k")
    monkeypatch.setattr(auth_context, "get_redis_client", lambda: None)
    monkeypatch.setattr(auth_context, "_counts", {})


client = TestClient(app)


def test_every_route_but_health_needs_the_key():
    for route in app.routes:
        path = getattr(route, "path", "")
        if path in ("/health", "/healthz", "/static"):
            continue
        method = next(iter(getattr(route, "methods", None) or {"GET"}))
        for headers in ({}, {"X-Service-Key": "wrong"}, {"X-Service-Key": ""}):
            assert client.request(method, path, headers=headers).status_code == 401, path
    assert client.get("/health").status_code == 200


def test_an_unset_key_opens_nothing(monkeypatch):
    monkeypatch.setattr(auth_context, "SERVICE_KEY", "")
    assert client.post("/ai/agent/query", json={}, headers={"X-Service-Key": ""}).status_code == 401


def post(visitor=None):
    # an invalid body is refused after the front door, so no model is called
    headers = {**KEY, **({"X-Client-IP": visitor} if visitor else {})}
    return client.post("/ai/agent/query", json=[], headers=headers).status_code


def test_one_visitor_is_limited_without_blocking_others(monkeypatch):
    monkeypatch.setattr(auth_context, "REQUESTS_PER_MINUTE", 3)
    assert [post("a") for _ in range(4)] == [422, 422, 422, 429]
    assert post("b") == 422


def test_all_visitors_share_a_daily_limit_but_internal_calls_do_not(monkeypatch):
    monkeypatch.setattr(auth_context, "REQUESTS_PER_DAY", 2)
    assert [post(v) for v in "abc"] == [422, 422, 429]
    assert post() == 422


def test_internal_http_calls_send_the_key():
    """A forgotten header would fail quietly, because these callers swallow errors."""
    missing = []
    for file in Path("app").rglob("*.py"):
        source = file.read_text(encoding="utf-8")
        if "httpx" not in source:
            continue
        for node in ast.walk(ast.parse(source)):
            if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                    and node.func.attr in ("get", "post")
                    and getattr(node.func.value, "id", "") in ("cx", "client", "http")
                    and "/tools/catalog.details" not in source  # public in Django
                    and not any(k.arg == "headers" for k in node.keywords)):
                missing.append(f"{file}:{node.lineno}")
    assert [m for m in missing if "vto_agent" not in m] == []  # vto_agent downloads images
