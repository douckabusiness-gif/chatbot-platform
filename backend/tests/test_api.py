"""
Test suite for Chatbot Platform API.
Run: pytest tests/ -v
"""
import pytest
from httpx import ASGITransport, AsyncClient
from app.main import app


@pytest.fixture
async def client():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac


# ── Health ──
@pytest.mark.asyncio
async def test_health(client):
    resp = await client.get("/api/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


# ── Auth ──
@pytest.mark.asyncio
async def test_login_invalid(client):
    resp = await client.post("/api/v1/auth/login", json={
        "email": "nobody@test.com", "password": "wrong"
    })
    assert resp.status_code == 401


@pytest.mark.asyncio
async def test_protected_routes(client):
    resp = await client.get("/api/v1/auth/users/me")
    assert resp.status_code == 403  # No token


# ── Chat API ──
@pytest.mark.asyncio
async def test_chat_send_invalid_widget(client):
    resp = await client.post("/api/v1/chat/send", json={
        "widget_key": "invalid-key",
        "visitor_id": "test_visitor",
        "message": "Bonjour",
        "language": "fr",
    })
    assert resp.status_code == 404


# ── Feedback ──
@pytest.mark.asyncio
async def test_feedback_submit_no_org(client):
    resp = await client.post("/api/v1/feedback", json={
        "rating": "positive",
        "comment": "Très utile !",
    })
    assert resp.status_code == 400  # Missing org_id


# ── Queue ──
@pytest.mark.asyncio
async def test_queue_protected(client):
    resp = await client.get("/api/v1/queue/stats")
    assert resp.status_code == 403  # No auth


# ── Widget Config ──
@pytest.mark.asyncio
async def test_widget_config_invalid(client):
    resp = await client.get("/api/v1/widget-api/config/invalid-key")
    assert resp.status_code == 404


# ── FAQ ──
@pytest.mark.asyncio
async def test_faq_no_widget(client):
    resp = await client.get("/api/v1/chat/faq?widget_key=invalid")
    assert resp.status_code == 200
    assert resp.json() == []
