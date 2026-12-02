"""Release behavior: browser isolation, quotas, static routes and failure gates."""
from fastapi import FastAPI
from fastapi.testclient import TestClient
import psycopg
import pytest

from app import main, production


@pytest.fixture
def release(monkeypatch, tmp_path):
    (tmp_path / "index.html").write_text("<h1>Vena release</h1>")
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / "app.js").write_text("console.log('Vena')")
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("SESSION_SECRET", "offline-test-session-secret-with-32-characters")
    monkeypatch.setenv("DATABASE_URL", "postgresql://unused-in-offline-tests")
    monkeypatch.setenv("FRONTEND_DIST", str(tmp_path))
    monkeypatch.setenv("COOKIE_SECURE", "false")
    monkeypatch.setattr(main.storage, "db_ok", lambda: True)
    monkeypatch.setattr(main.storage, "reserve_chat", lambda *args: True)
    monkeypatch.setattr(main.storage, "recent_messages", lambda session_id: [])
    monkeypatch.setattr(main.storage, "save_message", lambda *args: True)
    async def fake_stream(messages):
        yield "Offline release check"
    monkeypatch.setattr(main, "stream_answer", fake_stream)
    return tmp_path


def test_static_routes_do_not_expose_api_or_files(release):
    app = FastAPI()
    production.mount_frontend(app)
    with TestClient(app) as client:
        for path in ("/", "/ask"):
            response = client.get(path)
            assert "Vena release" in response.text
            assert response.headers["cache-control"] == "no-cache"
        assert client.get("/assets/app.js").status_code == 200
        for path in ("/.env", "/api/unknown", "/assets/missing.js", "/coach"):
            assert client.get(path).status_code == 404


def test_production_requires_valid_configuration(release, monkeypatch):
    monkeypatch.setenv("SESSION_SECRET", "too-short")
    with pytest.raises(RuntimeError, match="SESSION_SECRET"):
        with TestClient(main.app):
            pass


def test_browser_session_is_signed_and_ignores_supplied_session_id(release, monkeypatch):
    saved = []
    monkeypatch.setattr(main.storage, "save_message", lambda session_id, role, text: saved.append((session_id, role)) or True)
    params = {"session_id": "attacker-chosen", "prompt": "Hello"}
    with TestClient(main.app) as first, TestClient(main.app) as second:
        health = first.get("/api/health")
        assert "httponly" in health.headers["set-cookie"].lower()
        assert "samesite=strict" in health.headers["set-cookie"].lower()
        assert health.headers["cache-control"] == "no-store"
        assert first.get("/api/chat", params=params).status_code == 200
        second.get("/api/health")
        assert second.get("/api/chat", params=params).status_code == 200
    assert saved[0][0] != saved[2][0]
    assert all(session_id != "attacker-chosen" for session_id, _ in saved)


def test_missing_or_forged_cookie_cannot_start_model(release):
    with TestClient(main.app) as client:
        params = {"session_id": "x", "prompt": "Hello"}
        assert client.get("/api/chat", params=params).status_code == 403
        client.cookies.set(production.COOKIE, "forged.invalid")
        assert client.get("/api/chat", params=params).status_code == 403
        client.get("/api/health")
        assert client.get("/api/chat", params=params, headers={"Sec-Fetch-Site": "cross-site"}).status_code == 403


def test_limits_and_database_failure_do_not_call_model(release, monkeypatch):
    async def unexpected(messages):
        pytest.fail("Rejected requests must not call a model")
        yield "unreachable"
    monkeypatch.setattr(main, "stream_answer", unexpected)
    with TestClient(main.app) as client:
        client.get("/api/health")
        monkeypatch.setattr(main.storage, "reserve_chat", lambda *args: False)
        assert client.get("/api/chat", params={"session_id": "x", "prompt": "Hi"}).status_code == 429
        def db_down(*args):
            raise psycopg.OperationalError("FAKE-CONNECTION-SECRET")
        monkeypatch.setattr(main.storage, "reserve_chat", db_down)
        response = client.get("/api/chat", params={"session_id": "x", "prompt": "Hi"})
        assert response.status_code == 503
        assert "FAKE-CONNECTION-SECRET" not in response.text


def test_prompt_limits_and_readiness(release, monkeypatch):
    with TestClient(main.app) as client:
        client.get("/api/health")
        assert client.get("/api/chat", params={"session_id": "x", "prompt": "x" * 2001}).status_code == 422
        assert client.get("/api/chat", params={"session_id": "x", "prompt": "   "}).status_code == 400
        monkeypatch.setattr(main.storage, "db_ok", lambda: False)
        assert client.get("/api/ready").status_code == 503
        assert client.post("/api/coach", json={}).status_code == 404
