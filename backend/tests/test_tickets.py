from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from app.core.config import Settings
from app.services.database import initialize_database
from app.services.ticket_service import TicketFilter, TicketService
from app.services.database import connect
from app.api import routes
from app.main import app
from app.services.agent_models import TicketProposal
from fastapi.testclient import TestClient
from tests.helpers import authenticated_client


def make_settings(path: Path) -> Settings:
    return Settings(
        google_api_key=None, gemini_model="test", gemini_timeout_ms=1000, frontend_origins=(), embedding_model="test", chunk_size=800, chunk_overlap=150, retrieval_k=5, rag_max_distance=0.65,
        semantic_candidates=15, bm25_candidates=15, rrf_k=60, bm25_weight=1.0, semantic_weight=1.0, max_agent_iterations=3,
        ticket_db_path=path, chroma_db_path=path.parent / "chroma", knowledge_base_path=path.parent / "kb",
    )


def proposal(proposal_id="proposal-1", conversation_id="conversation-1"):
    return {"proposal_id": proposal_id, "conversation_id": conversation_id, "title": "Company VPN outage", "description": "VPN is unavailable for all employees.", "category": "network and connectivity", "priority": "Critical", "business_impact": "Nobody can access internal applications.", "target_response_time": "15 minutes", "escalation_required": True, "recommended_team": "incident lead and service owner", "troubleshooting_attempted": ["Checked status channel"], "citations": [{"title": "Ticket Priority Guidelines", "page_number": 1}]}


def test_database_initialization_and_persistence(tmp_path):
    settings = make_settings(tmp_path / "resolveai.db")
    service = TicketService(settings)
    created = service.create_from_proposal(proposal())
    assert created["ticket_id"] == "RES-0001"
    assert created["status"] == "Open"
    assert len(service.history("RES-0001")) == 1
    restarted = TicketService(settings)
    assert restarted.get("RES-0001")["proposal_id"] == "proposal-1"


def test_duplicate_creation_is_idempotent_and_concurrent(tmp_path):
    settings = make_settings(tmp_path / "resolveai.db")
    service = TicketService(settings)
    item = proposal()
    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(lambda _: service.create_from_proposal(item), range(4)))
    assert {result["ticket_id"] for result in results} == {"RES-0001"}
    assert service.list_tickets(TicketFilter()).get("total") == 1


def test_filters_stats_details_and_valid_status_history(tmp_path):
    service = TicketService(make_settings(tmp_path / "resolveai.db"))
    service.create_from_proposal(proposal())
    listing = service.list_tickets(TicketFilter(priority="Critical", search="VPN"))
    assert listing["total"] == 1
    assert service.stats()["critical_active"] == 1
    updated = service.update_status("RES-0001", "In Progress", "Agent assigned the incident team.")
    assert updated["status"] == "In Progress"
    updated = service.update_status("RES-0001", "Resolved")
    assert updated["resolved_at"]
    assert len(service.history("RES-0001")) == 3


def test_invalid_status_transition_and_missing_ticket(tmp_path):
    service = TicketService(make_settings(tmp_path / "resolveai.db"))
    service.create_from_proposal(proposal())
    with pytest.raises(ValueError):
        service.update_status("RES-0001", "Closed")
    with pytest.raises(LookupError):
        service.update_status("RES-9999", "In Progress")


def test_confirmation_endpoint_persists_and_repeats_idempotently(monkeypatch, tmp_path):
    settings = make_settings(tmp_path / "resolveai.db")
    service = TicketService(settings)
    item = TicketProposal.model_validate({**proposal("proposal-api"), "escalation_reason": "Company-wide outage."})

    class FakeAgent:
        def get_proposal(self, conversation_id, proposal_id):
            if conversation_id != item.conversation_id or proposal_id != item.proposal_id:
                raise ValueError("proposal mismatch")
            return item

        def approve_with_persistence(self, conversation_id, proposal_id, persist, owner_id=None):
            ticket = persist(item.model_dump())
            return {"status": "ticket_created", "proposal": item.model_dump(), "ticket": ticket, "message": "created"}

    monkeypatch.setattr(routes, "ticket_service", service)
    monkeypatch.setattr(routes, "agent_service", FakeAgent())
    client = authenticated_client()
    user_id = client.get("/api/auth/me").json()["user"]["id"]
    connection = connect(settings)
    connection.execute("INSERT INTO users (id, full_name, email, password_hash, role, account_status, account_type, created_at, updated_at) VALUES (?, ?, ?, ?, 'EMPLOYEE', 'ACTIVE', 'REGISTERED', 'now', 'now')", (user_id, "Test Employee", f"local-{user_id}@example.test", "not-used"))
    connection.close()
    payload = {"conversation_id": item.conversation_id, "proposal_id": item.proposal_id, "action": "approve"}
    first = client.post("/api/agent/confirm", json=payload)
    second = client.post("/api/agent/confirm", json=payload)
    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json()["ticket"]["ticket_id"] == second.json()["ticket"]["ticket_id"] == "RES-0001"
    assert client.get("/api/tickets/stats").json()["total"] == 1
