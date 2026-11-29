from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import app
from app.services.gemini_service import GeminiService, GeminiServiceError
from app.services.chroma_service import RetrievedChunk
from app.services.rag_service import RAGResponse, RAGService
from app.api import routes
from tests.helpers import authenticated_client


client = authenticated_client()


def test_health_does_not_call_gemini(monkeypatch):
    def fail_if_called(*args, **kwargs):
        raise AssertionError("health must not call Gemini")

    monkeypatch.setattr(routes.gemini_service, "generate_response", fail_if_called)
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_chat_returns_mocked_response(monkeypatch):
    captured = {}

    def mocked_response(message, history):
        captured["message"] = message
        captured["history"] = list(history)
        return RAGResponse("Restart the app, then test the connection again.", False, (), 0)

    monkeypatch.setattr(routes.rag_service, "chat", mocked_response)
    response = client.post(
        "/api/chat",
        json={
            "message": "My VPN disconnects during calls.",
            "history": [{"role": "assistant", "content": "What changed recently?"}],
        },
    )
    assert response.status_code == 200
    assert response.json()["response"].startswith("Restart")
    assert response.json()["guidance_type"] == "general-guidance"
    assert captured["message"].startswith("My VPN")
    assert captured["history"][0].role == "assistant"


def test_chat_rejects_empty_message():
    response = client.post("/api/chat", json={"message": "   "})
    assert response.status_code == 422


def test_chat_handles_missing_api_key(monkeypatch):
    settings = Settings(
        google_api_key=None,
        gemini_model="gemini-3.5-flash-lite",
        gemini_timeout_ms=15000,
        frontend_origins=(),
        embedding_model="sentence-transformers/all-MiniLM-L6-v2",
        chunk_size=800,
        chunk_overlap=150,
        retrieval_k=5,
        rag_max_distance=0.65,
        semantic_candidates=15,
        bm25_candidates=15,
        rrf_k=60,
        bm25_weight=1.0,
        semantic_weight=1.0,
        max_agent_iterations=3,
        ticket_db_path=routes.rag_service.chroma_service.settings.chroma_db_path.parent / "test-resolveai.db",
        chroma_db_path=routes.rag_service.chroma_service.settings.chroma_db_path,
        knowledge_base_path=routes.rag_service.chroma_service.settings.knowledge_base_path,
    )
    missing_key_service = GeminiService(settings)
    class EmptyChroma:
        def retrieve(self, query):
            return []

    monkeypatch.setattr(routes, "rag_service", RAGService(gemini_service=missing_key_service, chroma_service=EmptyChroma()))
    response = client.post("/api/chat", json={"message": "How do I troubleshoot Wi-Fi?"})
    assert response.status_code == 503
    assert "GOOGLE_API_KEY" in response.json()["detail"]


def test_gemini_history_maps_assistant_role_to_model():
    contents = GeminiService._contents([], "current question")
    assert contents[-1].role == "user"
    history_contents = GeminiService._contents(
        [type("Turn", (), {"role": "assistant", "content": "previous answer"})()],
        "current question",
    )
    assert history_contents[0].role == "model"


def test_chat_maps_rate_limit_to_friendly_error(monkeypatch):
    def rate_limited(*args, **kwargs):
        raise GeminiServiceError("rate_limited", "Gemini is temporarily rate-limited. Please try again shortly.")

    monkeypatch.setattr(routes.rag_service, "chat", lambda message, history: rate_limited(message, history))
    response = client.post("/api/chat", json={"message": "My email is not syncing."})
    assert response.status_code == 429
    assert response.json()["detail"] == "Gemini is temporarily rate-limited. Please try again shortly."


def test_rag_validates_citations_and_returns_source_metadata():
    chunk = RetrievedChunk(
        source_id="TECH-NET-002:fingerprint:p1:c0:hash",
        text="Restart Wi-Fi and check the approved network.",
        title="Wi-Fi Connectivity",
        filename="WiFi_Connectivity.pdf",
        category="technical",
        page_number=1,
        fictional=False,
        source_references=("https://example.test/reference",),
        distance=0.2,
        similarity=0.8,
    )

    class FakeChroma:
        def retrieve(self, query):
            return [chunk]

    class FakeGemini:
        def generate_response(self, message, history, system_instruction=None):
            return "Try the safe restart steps. [source:TECH-NET-002:fingerprint:p1:c0:hash]"

    result = RAGService(gemini_service=FakeGemini(), chroma_service=FakeChroma()).chat("Wi-Fi is down")
    assert result.grounded is True
    assert result.sources[0].used is True
    assert "[source:" not in result.answer


def test_rag_marks_unvalidated_citations_as_unused():
    chunk = RetrievedChunk("known-source", "Known context", "Known title", "known.pdf", "technical", 2, False, (), 0.2, 0.8)

    class FakeChroma:
        def retrieve(self, query):
            return [chunk]

    class FakeGemini:
        def generate_response(self, message, history, system_instruction=None):
            return "This answer cites [source:invented-source]."

    result = RAGService(gemini_service=FakeGemini(), chroma_service=FakeChroma()).chat("Question")
    assert result.grounded is False
    assert result.sources[0].used is False
    assert "invented-source" not in result.answer


def test_retrieval_query_ignores_history_for_topic_changes():
    history = [
        type("Turn", (), {"role": "user", "content": "What are the ticket priority levels?"})(),
        type("Turn", (), {"role": "assistant", "content": "Critical, High, Medium, and Low."})(),
    ]
    query = RAGService._retrieval_query("My VPN keeps disconnecting. How can I fix it?", history)
    assert query == "My VPN keeps disconnecting. How can I fix it?"


def test_retrieval_query_uses_only_latest_user_context_for_ambiguous_follow_up():
    history = [
        type("Turn", (), {"role": "user", "content": "How is a ticket priority selected?"})(),
        type("Turn", (), {"role": "assistant", "content": "It depends on business impact."})(),
    ]
    query = RAGService._retrieval_query("What about the response time?", history)
    assert query == "How is a ticket priority selected?\nWhat about the response time?"


def test_knowledge_base_stats_and_documents_are_persisted():
    stats_response = client.get("/api/knowledge-base/stats")
    documents_response = client.get("/api/knowledge-base/documents")
    assert stats_response.status_code == 200
    assert documents_response.status_code == 200
    assert stats_response.json()["status"] == "indexed"
    assert stats_response.json()["document_count"] == 15
    assert stats_response.json()["chunk_count"] == 78
    assert stats_response.json()["embedding_dimensions"] == 384
    assert len(documents_response.json()) == 15


def test_empty_knowledge_base_rebuilds_from_committed_pdfs(monkeypatch):
    from types import SimpleNamespace

    from app.services import knowledge_base_service

    class EmptyChroma:
        def __init__(self, settings):
            self.settings = settings

        def stats(self):
            return {"status": "empty", "document_count": 0, "chunk_count": 0}

        def index(self, documents, issues):
            assert documents == ["processed-pdf"]
            assert issues == []
            return {"status": "indexed", "document_count": 15, "chunk_count": 78, "embedding_dimensions": 384}

    class PdfProcessor:
        def __init__(self, settings):
            self.settings = settings

        def discover_pdfs(self):
            return ["one.pdf"]

        def process_all(self):
            return ["processed-pdf"], []

    monkeypatch.setattr(knowledge_base_service, "ChromaService", EmptyChroma)
    monkeypatch.setattr(knowledge_base_service, "DocumentProcessingService", PdfProcessor)
    result = knowledge_base_service.ensure_knowledge_base(SimpleNamespace(knowledge_base_path="backend/knowledge_base"))
    assert result["document_count"] == 15
    assert result["chunk_count"] == 78

