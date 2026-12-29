"""Try-on must not fetch arbitrary addresses, and must stop at its daily limit."""
import asyncio

import pytest

from app.agents import vto_agent
from app.core import auth_context


@pytest.mark.parametrize("url", [
    "http://169.254.169.254/latest/meta-data/", "http://images.pexels.com/a.jpg", "file:///etc/passwd",
    "/static/../../.env", "https://images.pexels.com@evil.test/a.jpg", "https://images.pexels.com.evil.test/a", "", None,
])
def test_only_catalogue_images_are_fetched(url, monkeypatch):
    monkeypatch.setattr(vto_agent.httpx, "AsyncClient", lambda: pytest.fail(f"fetched {url}"))
    assert asyncio.run(vto_agent.fetch_image(url)) is None


def test_daily_limit_stops_before_the_paid_call(monkeypatch):
    calls = []
    monkeypatch.setenv("REPLICATE_API_TOKEN", "unused")
    monkeypatch.setattr(auth_context, "get_redis_client", lambda: None)
    monkeypatch.setattr(auth_context, "_counts", {})
    monkeypatch.setattr(vto_agent, "TRYONS_PER_DAY", 1)
    monkeypatch.setattr(vto_agent.replicate.models, "get", lambda name: calls.append(name) or 1 / 0)
    task = {"imageData": "abc", "items": [{"title": "Tee", "type": "tee", "imageUrl": "https://shop.test/a.png"}]}
    results = [asyncio.run(vto_agent.VTOAgent("t").run(task, {})) for _ in range(2)]
    assert len(calls) == 1
    assert "limit for today" in results[1].errors[0]
