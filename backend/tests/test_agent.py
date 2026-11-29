from types import SimpleNamespace

import pytest

from fastapi.testclient import TestClient

from app.api import routes
from app.main import app
from app.services.agent_graph import AgentService
from app.services.agent_models import TicketProposal
from app.services.agent_tools import _assess_priority, _classify_issue, _extract_business_impact, _search_knowledge_base
from app.services.chroma_service import RetrievedChunk
from app.services.gemini_service import ChatTurn, GeminiServiceError
from tests.helpers import authenticated_client


client = authenticated_client()


def test_classification_and_policy_priority_are_structured():
    assert _classify_issue("My VPN keeps disconnecting")['category'] == "network and connectivity"
    result = _assess_priority(
        "Our company VPN is down for all employees",
        "Nobody can access internal applications",
        "all employees",
        [{"title": "Ticket Priority Guidelines", "page_number": 1, "source_id": "policy-page-1", "text": "Critical Company-wide service outage 15 minutes."}],
    )
    assert result["priority"] == "Critical"
    assert result["target_response_time"] == "15 minutes"
    assert _classify_issue("I want to install Visual Studio Code and the installer requires administrator permission on my laptop.")["category"] == "software"


@pytest.mark.parametrize(
    ("description", "impact", "blocked", "workaround", "expected_priority", "target"),
    [
        ("Employee cannot log in", "Essential work is blocked.", True, False, "High", "1 hour"),
        ("Office printer unavailable", "A workaround is available.", False, True, "Medium", "4 hours"),
        ("Approved software installation", "Regular work is unaffected. Not urgent.", False, None, "Low", "24 hours"),
    ],
)
def test_all_noncritical_priorities_use_retrieved_policy_evidence(description, impact, blocked, workaround, expected_priority, target):
    result = _assess_priority(
        description,
        impact,
        "requesting employee",
        [{"title": "Ticket Priority Guidelines", "page_number": 1, "source_id": "policy-page-1", "text": "Critical Company-wide service outage 15 minutes. High essential work 1 hour. Medium workaround 4 hours. Low general requests and non-urgent issues 24 hours."}],
        essential_work_blocked=blocked,
        workaround_available=workaround,
        reported_urgency="not urgent" if expected_priority == "Low" else None,
    )
    assert result["priority"] == expected_priority
    assert result["target_response_time"] == target


def test_business_impact_extracts_explicit_low_priority_details():
    result = _extract_business_impact("I want to install Visual Studio Code on my Windows 11 company laptop. The software is approved, but the installer requires administrator permission. I can continue my regular work, so this is not urgent. Please prepare a support ticket.")
    assert result["essential_work_blocked"] is False
    assert result["reported_urgency"] == "not urgent"
    assert result["explicit_ticket_request"] is True
    assert result["affected_service_or_device"] == "visual studio code"


def test_priority_tool_performs_targeted_policy_retrieval(monkeypatch):
    policy_chunk = RetrievedChunk("priority-page-1", "Critical Company-wide service outage 15 minutes. Low General requests and non-urgent issues 24 hours.", "Ticket Priority Guidelines", "Ticket_Priority_Guidelines.pdf", "policies", 1, True, (), 0.2, 0.8, "POLICY-IT-004")

    class PolicyOnlyChroma:
        def retrieve(self, query, k=5):
            assert "Ticket Priority Guidelines" in query
            return [policy_chunk]

    monkeypatch.setattr("app.services.agent_tools._CHROMA", PolicyOnlyChroma())
    result = _assess_priority("Visual Studio Code installation needs admin permission", "Regular work is unaffected. Not urgent.", "requesting employee", [])
    assert result["priority"] == "Low"
    assert result["target_response_time"] == "24 hours"
    assert result["targeted_retrieval"]


def test_search_tool_keeps_full_chunk_separate_from_frontend_preview(monkeypatch):
    full_text = "Standard support priorities\nCritical\nCompany-wide service outage\n15 minutes\n" + ("Additional policy detail. " * 30)
    chunk = RetrievedChunk("policy-page-1", full_text, "Ticket Priority Guidelines", "Ticket_Priority_Guidelines.pdf", "policies", 1, True, (), 0.2, 0.8, "POLICY-IT-004")

    class FakeChroma:
        def retrieve(self, query):
            return [chunk]

    monkeypatch.setattr("app.services.agent_tools._CHROMA", FakeChroma())
    result = _search_knowledge_base("critical ticket response time")
    assert result["chunks"][0]["text"] == full_text
    assert result["chunks"][0]["preview"] == full_text[:320]
    assert "15 minutes" in result["chunks"][0]["text"]


def test_agent_final_context_uses_full_evidence_not_preview():
    class NoKeyGemini:
        settings = SimpleNamespace(google_api_key=None)

    service = AgentService(NoKeyGemini())
    state = {"current_request": "What is the response time for a critical support ticket?", "issue_category": "", "proposed_priority": None, "target_response_time": None, "escalation_assessment": {}, "retrieved_evidence": [{"source_id": "policy-page-1", "title": "Ticket Priority Guidelines", "page_number": 1, "preview": "Critical Company-wide servi…", "text": "Critical Company-wide service outage; target response time 15 minutes."}], "source_citations": []}
    prompt = service._summary_for_model(state)
    assert "target response time 15 minutes" in prompt
    assert "servi…" not in prompt


def test_agent_validates_exact_retrieved_document_id_as_citation():
    class NoKeyGemini:
        settings = SimpleNamespace(google_api_key=None)

    service = AgentService(NoKeyGemini())
    state = {"source_citations": [{"source_id": "policy-page-1", "document_id": "POLICY-IT-002", "used": False}]}
    cleaned = service._validate_agent_citations("See POLICY-IT-002 for the reset rules.", state)
    assert cleaned == "See POLICY-IT-002 for the reset rules."
    assert state["source_citations"][0]["used"] is True


def test_informational_policy_question_does_not_force_classification():
    class NoKeyGemini:
        settings = SimpleNamespace(google_api_key=None)

    service = AgentService(NoKeyGemini())
    assert service._fallback_plan("What is the response time for a critical support ticket?") == ["search_knowledge_base"]


def test_agent_graph_uses_safe_fallback_without_gemini(monkeypatch):
    class EmptyChroma:
        def retrieve(self, query):
            return []

    monkeypatch.setattr("app.services.agent_tools._CHROMA", EmptyChroma())

    class NoKeyGemini:
        settings = SimpleNamespace(google_api_key=None)

        def generate_tool_calls(self, *args, **kwargs):
            raise GeminiServiceError("missing_api_key", "missing")

        def generate_response(self, *args, **kwargs):
            return "General guidance."

    state = AgentService(NoKeyGemini()).run("conversation-a", "I have an IT problem.", [])
    assert state["clarification_required"] is True
    assert "affected service" in state["final_response"]


def test_agent_falls_back_to_local_rag_when_tool_selection_is_temporarily_unavailable(monkeypatch):
    chunk = RetrievedChunk(
        "policy-page-1",
        "Password resets require identity verification and the approved self-service workflow.",
        "Password Reset Policy",
        "Password_Reset_Policy.pdf",
        "policies",
        1,
        True,
        (),
        0.2,
        0.8,
        "POLICY-IT-002",
    )

    class FakeChroma:
        def retrieve(self, query, k=5):
            return [chunk]

    monkeypatch.setattr("app.services.agent_tools._CHROMA", FakeChroma())

    class TemporarilyUnavailableGemini:
        settings = SimpleNamespace(google_api_key="configured")

        def generate_tool_calls(self, *args, **kwargs):
            raise GeminiServiceError("upstream_unavailable", "temporary provider failure")

        def generate_response(self, *args, **kwargs):
            return "Use the approved password-reset workflow and complete identity verification."

    state = AgentService(TemporarilyUnavailableGemini()).run(
        "conversation-rag-fallback",
        "What is the password reset policy?",
        [],
    )
    assert state["error"] is None
    assert state["selected_tools"] == ["search_knowledge_base"]
    assert state["source_citations"]
    assert "approved password-reset workflow" in state["final_response"]


def test_confirmation_is_conversation_scoped_and_idempotent():
    class NoKeyGemini:
        settings = SimpleNamespace(google_api_key=None)

    service = AgentService(NoKeyGemini())
    proposal = TicketProposal(
        proposal_id="proposal-test", conversation_id="conversation-a", title="Printer", description="Printer issue", category="hardware", priority="Medium", business_impact="Workaround available", escalation_required=False, escalation_reason="No trigger", status="awaiting_confirmation",
    )
    service._proposals[proposal.proposal_id] = proposal
    approved = service.confirm("conversation-a", "proposal-test", "approve", ticket={"ticket_id": "RES-0001", "status": "Open"})
    assert approved["status"] == "ticket_created"
    repeated = service.confirm("conversation-a", "proposal-test", "approve", ticket={"ticket_id": "RES-0001", "status": "Open"})
    assert repeated["ticket"]["ticket_id"] == "RES-0001"


def test_outage_workflow_prepares_confirmation_only_ticket_proposal(monkeypatch):
    class FakeChroma:
        def retrieve(self, query):
            return [
                RetrievedChunk("priority-page-1", "Critical Company-wide service outage 15 minutes.", "Ticket Priority Guidelines", "Ticket_Priority_Guidelines.pdf", "policies", 1, True, (), 0.2, 0.8, "POLICY-IT-004"),
                RetrievedChunk("escalation-page-1", "Escalate company-wide incidents to the incident lead and service owner.", "Ticket Escalation Policy", "Ticket_Escalation_Policy.pdf", "policies", 1, True, (), 0.2, 0.8, "POLICY-IT-003"),
            ]

    monkeypatch.setattr("app.services.agent_tools._CHROMA", FakeChroma())

    class NoKeyGemini:
        settings = SimpleNamespace(google_api_key=None)

        def generate_tool_calls(self, *args, **kwargs):
            raise GeminiServiceError("missing_api_key", "missing")

        def generate_response(self, *args, **kwargs):
            return "A critical proposal is ready for your confirmation."

    service = AgentService(NoKeyGemini())
    state = service.run("conversation-outage", "Our company VPN is down for all employees, and nobody can access internal applications.", [])
    assert state["proposed_priority"] == "Critical"
    assert state["target_response_time"] == "15 minutes"
    assert state["confirmation_status"] == "awaiting_confirmation"
    proposal = state["pending_ticket_proposal"]
    assert proposal["proposal_id"]
    assert "submitted" not in proposal["status"]
    try:
        service.confirm("conversation-b", "proposal-test", "cancel")
        assert False, "cross-conversation confirmation must fail"
    except ValueError:
        pass


def test_low_priority_installation_request_prepares_proposal_without_clarification(monkeypatch):
    technical = RetrievedChunk("software-page-1", "Approved software installation requires administrator permission.", "Software Installation", "Software_Installation.pdf", "technical", 1, False, (), 0.2, 0.8, "TECH-SW-001")
    policy = RetrievedChunk("priority-page-1", "Low General requests and non-urgent issues 24 hours.", "Ticket Priority Guidelines", "Ticket_Priority_Guidelines.pdf", "policies", 1, True, (), 0.2, 0.8, "POLICY-IT-004")

    class FakeChroma:
        def retrieve(self, query, k=5):
            return [policy] if "Ticket Priority Guidelines" in query else [technical]

    monkeypatch.setattr("app.services.agent_tools._CHROMA", FakeChroma())

    class NoKeyGemini:
        settings = SimpleNamespace(google_api_key=None)

        def generate_tool_calls(self, *args, **kwargs):
            raise GeminiServiceError("missing_api_key", "missing")

        def generate_response(self, *args, **kwargs):
            return "A low-priority proposal is ready."

    service = AgentService(NoKeyGemini())
    state = service.run("conversation-low", "I want to install Visual Studio Code on my Windows 11 company laptop. The software is approved by our company, but the installer requires administrator permission. I can continue my regular work, so this is not urgent. Please prepare a support ticket.", [])
    assert state["issue_category"] == "software"
    assert state["proposed_priority"] == "Low"
    assert state["target_response_time"] == "24 hours"
    assert state["clarification_required"] is False
    assert state["pending_ticket_proposal"]["priority"] == "Low"


def test_cancellation_resolves_proposal_without_ticket():
    class NoKeyGemini:
        settings = SimpleNamespace(google_api_key=None)

    service = AgentService(NoKeyGemini())
    proposal = TicketProposal(
        proposal_id="proposal-cancel", conversation_id="conversation-cancel", title="Printer", description="Printer issue", category="hardware", priority="Medium", business_impact="Workaround available", escalation_required=False, escalation_reason="No trigger", status="awaiting_confirmation",
    )
    service._proposals[proposal.proposal_id] = proposal
    cancelled = service.confirm("conversation-cancel", "proposal-cancel", "cancel")
    assert cancelled["status"] == "cancelled"
    assert "ticket" not in cancelled


def test_agent_endpoint_preserves_structured_response(monkeypatch):
    class FakeAgent:
        def run(self, conversation_id, message, history, owner_id=None):
            return {
                "conversation_id": conversation_id, "final_response": "I found a safe step.", "source_citations": [], "agent_activity_events": [{"event": "tool_completed", "label": "Completed search_knowledge_base", "detail": "Retrieved 1 relevant chunk."}], "tool_execution_results": [], "confirmation_status": "not_applicable", "issue_category": "network and connectivity", "proposed_priority": None, "target_response_time": None, "escalation_assessment": {}, "pending_ticket_proposal": None, "error": None,
            }

    monkeypatch.setattr(routes, "agent_service", FakeAgent())
    response = client.post("/api/agent/chat", json={"conversation_id": "conversation-test", "message": "My VPN is slow.", "history": []})
    assert response.status_code == 200
    assert response.json()["conversation_id"] == "conversation-test"
    assert response.json()["agent_activity"][0]["event"] == "tool_completed"


def test_agent_endpoint_does_not_expose_full_tool_evidence(monkeypatch):
    class FakeAgent:
        def run(self, conversation_id, message, history, owner_id=None):
            return {
                "conversation_id": conversation_id,
                "final_response": "Grounded response.",
                "source_citations": [],
                "agent_activity_events": [],
                "tool_execution_results": [{
                    "tool": "search_knowledge_base",
                    "status": "completed",
                    "result": {"count": 1, "chunks": [{"source_id": "source-1", "text": "PRIVATE FULL CHUNK CONTENT", "preview": "Short preview"}]},
                }],
                "confirmation_status": "not_applicable",
                "issue_category": None,
                "proposed_priority": None,
                "target_response_time": None,
                "escalation_assessment": {},
                "pending_ticket_proposal": None,
                "error": None,
            }

    monkeypatch.setattr(routes, "agent_service", FakeAgent())
    response = client.post("/api/agent/chat", json={"conversation_id": "safe-output", "message": "What is in the knowledge base?", "history": []})
    assert response.status_code == 200
    tool_result = response.json()["tools_executed"][0]
    assert tool_result["summary"]["source_ids"] == ["source-1"]
    assert "PRIVATE FULL CHUNK CONTENT" not in response.text
