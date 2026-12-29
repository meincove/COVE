"""Whole chat turns on the route the shop uses, with scripted model answers and no network."""
import json
from types import SimpleNamespace as N
from unittest.mock import MagicMock

import httpx
import litellm
import pytest
from fastapi.testclient import TestClient

from app.core import auth_context
from app.main import app
from app.mcp_agents.verifier import verifier
from app.providers.llm import LLMClient
from app.routes import agent


@pytest.fixture
def chat(monkeypatch):
    """Returns (say, sent): say(message, intent, verdict) gives the turn's events; sent lists outgoing requests."""
    sent, script = [], {}

    def answer(messages):
        prompt = messages[0]["content"]
        if "intent classifier" in prompt:
            return {"intent": script["intent"], "filters": {"type": "hoodie"}}
        if "Conversation Context Resolver" in prompt:
            return {"resolved_query": script["message"], "modification_type": "new_topic"}
        if "Fashion Context Translator" in prompt:
            return {"semantic_query": script["message"], "filters": {}}
        if "Quality Assurance Verifier" in prompt:
            return {"status": script["verdict"], "refined_query": "hoodie", "refined_answer": "Here you go."}
        return {"exact_match": True, "should_recommend": True}

    async def acompletion(**kw):
        return N(choices=[N(message=N(content=json.dumps(answer(kw["messages"]))))])

    def blocking(**kw):
        sent.append("BLOCKING MODEL CALL")
        raise RuntimeError

    async def generate(self, messages, *a, **kw):
        return "Some hoodies."

    async def no_network(self, request, **kw):
        sent.append(str(request.url))
        return httpx.Response(200, json={}, request=request)

    async def search(payload):
        return {"items": [{"variantId": "V-1", "slug": "v-1", "url": "/product/v-1", "title": "Hoodie", "type": "hoodie", "price": 40.0}]}

    monkeypatch.setattr(auth_context, "SERVICE_KEY", "k")
    monkeypatch.setattr(litellm, "acompletion", acompletion)
    monkeypatch.setattr(verifier, "acompletion", acompletion)
    monkeypatch.setattr(litellm, "completion", blocking)
    monkeypatch.setattr(LLMClient, "generate", generate)
    monkeypatch.setattr(httpx.AsyncClient, "send", no_network)
    monkeypatch.setattr(agent, "_call_recs_suggest", search)
    monkeypatch.setattr(agent, "get_conn", MagicMock())
    monkeypatch.setattr(agent, "_parse_query_attrs", lambda conn, q: {})
    client = TestClient(app, headers={"X-Service-Key": "k"})

    def say(message, intent, verdict="PASS"):
        script.update(message=message, intent=intent, verdict=verdict)
        body = client.post("/ai/agent/query-stream", json={"message": message, "guestSessionId": "g1"}).text
        return {
            event.split("\n")[0].removeprefix("event: "): json.loads(event.split("data: ", 1)[1])
            for event in body.strip().split("\n\n")
        }

    return say, sent


@pytest.mark.parametrize("verdict", ["PASS", "RETRY"])
def test_a_search_answers_whatever_the_verifier_says(chat, verdict):
    say, sent = chat
    events = say("show me hoodies", "recommendations", verdict)
    assert "error" not in events
    assert "BLOCKING MODEL CALL" not in sent  # it would freeze every other shopper
    assert events["done"]["items"][0]["variantId"] == "V-1"


def test_asking_for_checkout_starts_no_payment(chat):
    say, sent = chat
    events = say("checkout please", "checkout_ready")
    assert events["checkout"]["checkoutPageUrl"] == "/checkoutpage"
    assert not [url for url in sent if "/payments/" in url]
