from pathlib import Path
from uuid import uuid4

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import app
from app.services.auth_service import create_user
from app.services.ticket_service import TicketFilter, TicketService


def _client() -> TestClient:
    return TestClient(app)


def _settings(path: Path) -> Settings:
    return Settings(
        google_api_key=None, gemini_model="test", gemini_timeout_ms=1000, frontend_origins=(), embedding_model="test",
        chunk_size=800, chunk_overlap=150, retrieval_k=5, rag_max_distance=0.65, semantic_candidates=15,
        bm25_candidates=15, rrf_k=60, bm25_weight=1.0, semantic_weight=1.0, max_agent_iterations=3,
        ticket_db_path=path, chroma_db_path=path.parent / "chroma", knowledge_base_path=path.parent / "kb",
    )


def _register(client: TestClient, suffix: str) -> dict:
    result = client.post("/api/auth/register", json={"full_name": "Security Test", "email": f"security-{suffix}@example.test", "password": "correct horse battery staple"})
    assert result.status_code == 200, result.text
    csrf = client.cookies.get("resolveai_csrf")
    client.headers.update({"X-CSRF-Token": csrf})
    return result.json()["user"]


def test_registration_login_and_protected_endpoint():
    client = _client()
    suffix = uuid4().hex
    user = _register(client, suffix)
    assert user["role"] == "EMPLOYEE"
    assert client.get("/api/auth/me").json()["user"]["email"] == f"security-{suffix}@example.test"
    assert client.get("/api/tickets").status_code == 200
    assert client.get("/api/knowledge-base/stats").status_code == 200
    assert client.get("/api/knowledge-base/documents").status_code == 200
    assert client.post("/api/chat", json={"message": "hello"}, headers={"X-CSRF-Token": "wrong"}).status_code == 403

    duplicate = _client().post("/api/auth/register", json={"full_name": "Duplicate", "email": f"SECURITY-{suffix}@example.test", "password": "correct horse battery staple"})
    assert duplicate.status_code == 409

    logged_in = _client()
    response = logged_in.post("/api/auth/login", json={"email": f"SECURITY-{suffix}@example.test", "password": "correct horse battery staple"})
    assert response.status_code == 200
    assert logged_in.get("/api/auth/me").status_code == 200
    assert logged_in.post("/api/auth/logout", json={}).status_code == 200
    assert logged_in.get("/api/tickets").status_code == 401
    assert logged_in.post("/api/auth/login", json={"email": f"SECURITY-{suffix}@example.test", "password": "wrong password"}).status_code == 401


def test_in_memory_bearer_fallback_requires_csrf_for_mutations():
    client = _client()
    suffix = uuid4().hex
    response = client.post("/api/auth/register", json={"full_name": "Bearer Test", "email": f"bearer-{suffix}@example.test", "password": "correct horse battery staple"})
    assert response.status_code == 200
    payload = response.json()
    client.cookies.clear()
    headers = {"Authorization": f"Bearer {payload['access_token']}"}
    assert client.get("/api/tickets", headers=headers).status_code == 200
    assert client.post("/api/agent/confirm", json={"conversation_id": "missing", "proposal_id": "missing", "action": "cancel"}, headers=headers).status_code == 403
    headers["X-CSRF-Token"] = payload["csrf_token"]
    assert client.post("/api/agent/confirm", json={"conversation_id": "missing", "proposal_id": "missing", "action": "cancel"}, headers=headers).status_code == 409


def test_production_style_bearer_preflight_allows_required_headers():
    from app.main import app

    original_origins = app.allow_origins
    app.allow_origins = ["https://sanket-378.github.io"]
    try:
        response = _client().options(
            "/api/agent/chat",
            headers={
                "Origin": "https://sanket-378.github.io",
                "Access-Control-Request-Method": "POST",
                "Access-Control-Request-Headers": "authorization,content-type,x-csrf-token",
            },
        )
    finally:
        app.allow_origins = original_origins
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "https://sanket-378.github.io"
    assert "Authorization" in response.headers["access-control-allow-headers"]


def test_demo_session_is_employee_scoped_and_has_expiry():
    client = _client()
    response = client.post("/api/auth/demo")
    assert response.status_code == 200
    user = response.json()["user"]
    assert user["role"] == "EMPLOYEE"
    assert user["account_type"] == "DEMO"
    assert response.json()["expires_at"]


def test_ticket_owner_filtering_and_admin_visibility(tmp_path):
    settings = _settings(tmp_path / "security.db")
    service = TicketService(settings)
    first = create_user("First Employee", f"first-{uuid4().hex}@example.test", "correct horse battery staple", settings=settings)
    second = create_user("Second Employee", f"second-{uuid4().hex}@example.test", "correct horse battery staple", settings=settings)
    proposal = {"proposal_id": "owner-proposal", "conversation_id": "owner-conversation", "title": "Owner ticket", "description": "Private issue", "category": "software", "priority": "Low", "business_impact": "Not urgent", "owner_id": first.id}
    ticket = service.create_from_proposal(proposal, owner_id=first.id)
    assert service.list_tickets(TicketFilter(), owner_id=first.id)["total"] == 1
    assert service.get(ticket["ticket_id"], owner_id=second.id) is None
    assert service.history(ticket["ticket_id"], owner_id=second.id) == []
    assert service.stats(owner_id=second.id)["total"] == 0
    assert service.get(ticket["ticket_id"], admin=True)["ticket_id"] == ticket["ticket_id"]

