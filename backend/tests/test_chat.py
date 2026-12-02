"""Offline checks for provider authentication, SSE completion, and safe failures."""
import asyncio
import json

import httpx
import pytest
from fastapi.testclient import TestClient

from app import inference, main

FAKE_KEY = "FAKE-OPENAI-KEY-FOR-OFFLINE-TESTS"
CLIENT = httpx.AsyncClient


@pytest.fixture(autouse=True)
def isolated_key(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", FAKE_KEY)
    monkeypatch.setenv("OPENROUTER_API_KEY", "")
    monkeypatch.setattr(inference, "chat_config", lambda: {
        "provider": "openai", "model": "offline-test-model", "max_output_tokens": 100,
    })


def mock_api(monkeypatch, handler):
    monkeypatch.setattr(inference.httpx, "AsyncClient", lambda **kwargs: CLIENT(
        transport=httpx.MockTransport(handler), **kwargs,
    ))


def collect():
    async def read():
        return "".join([part async for part in inference.stream_answer([{"role": "user", "content": "Hello"}])])
    return asyncio.run(read())


def test_openai_stream_and_key_only_in_header(monkeypatch):
    def handler(request):
        assert str(request.url) == inference.OPENAI_URL
        assert request.headers["Authorization"] == f"Bearer {FAKE_KEY}"
        body = json.loads(request.content)
        assert FAKE_KEY not in request.content.decode()
        assert body["store"] is False and body["stream"] is True
        assert body["input"] == [{"role": "user", "content": "Hello"}]
        return httpx.Response(200, text='data: {"type":"response.output_text.delta","delta":"Hello!"}\n\ndata: {"type":"response.completed"}\n\n')
    mock_api(monkeypatch, handler)
    assert collect() == "Hello!"


@pytest.mark.parametrize("status", [401, 429, 500])
def test_upstream_failures_do_not_echo_secrets(monkeypatch, status):
    mock_api(monkeypatch, lambda request: httpx.Response(status, text=FAKE_KEY))
    with pytest.raises(inference.ModelError) as error:
        collect()
    assert FAKE_KEY not in str(error.value)


def test_interrupted_stream_is_not_success(monkeypatch):
    mock_api(monkeypatch, lambda request: httpx.Response(200, text='data: {"type":"response.output_text.delta","delta":"Partial"}\n\n'))
    with pytest.raises(inference.ModelError, match="interrupted"):
        collect()


def test_no_key_stays_offline(monkeypatch):
    monkeypatch.setenv("OPENAI_API_KEY", "")
    def unexpected_request(request):
        pytest.fail("Demo mode must not contact the model")
    mock_api(monkeypatch, unexpected_request)
    assert inference.llm_mode() == "sample"
    assert "sample response" in collect()


def test_failed_chat_does_not_save_partial_assistant_or_key(monkeypatch):
    saved = []
    monkeypatch.setattr(main.storage, "save_message", lambda session, role, content: saved.append((role, content)) or True)
    mock_api(monkeypatch, lambda request: httpx.Response(401, text=FAKE_KEY))
    with TestClient(main.app) as client:
        response = client.get("/api/chat", params={"session_id": "offline-failure", "prompt": "Hello"})
    assert "event: failure" in response.text
    assert "event: done" not in response.text
    assert FAKE_KEY not in response.text
    assert saved == [("user", "Hello")]
    assert FAKE_KEY not in repr(main.state.history("offline-failure"))


def test_completed_chat_saves_both_messages(monkeypatch):
    saved = []
    monkeypatch.setattr(main.storage, "save_message", lambda session, role, content: saved.append((role, content)) or True)
    mock_api(monkeypatch, lambda request: httpx.Response(200, text='data: {"type":"response.output_text.delta","delta":"Hello!"}\n\ndata: {"type":"response.completed"}\n\n'))
    with TestClient(main.app) as client:
        response = client.get("/api/chat", params={"session_id": "offline-success", "prompt": "Hello"})
    assert "event: done" in response.text and '"saved": true' in response.text
    assert saved == [("user", "Hello"), ("assistant", "Hello!")]
