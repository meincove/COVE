"""If embeddings are down, /ai/rag/query must fall back to keyword search, not crash."""
import contextlib

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.routes import rag


def test_keyword_fallback_when_embeddings_fail(monkeypatch):
    calls = []

    async def broken_hybrid(**kwargs):
        raise RuntimeError("embedding provider unavailable")

    def keyword_sync(query, kind, top_k, filters=None):
        calls.append((query, kind))
        return []

    monkeypatch.setattr(rag, "get_conn", lambda: contextlib.nullcontext(object()))
    monkeypatch.setattr(rag, "search_hybrid", broken_hybrid)
    monkeypatch.setattr("app.vector.store._search_keyword_sync", keyword_sync)
    monkeypatch.setattr(rag, "_parse_query_attrs", lambda conn, q: {})

    app = FastAPI()
    app.include_router(rag.router)
    response = TestClient(app).post(
        "/ai/rag/query", json={"query": "linen shirt", "intent": "product"}
    )

    assert response.status_code == 200, response.text
    assert calls == [("linen shirt", "product")]
