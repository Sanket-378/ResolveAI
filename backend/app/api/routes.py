import sqlite3
from typing import Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field, field_validator

from app.services.chroma_service import ChromaService
from app.services.agent_graph import AgentService
from app.services.agent_models import TicketProposal
from app.services.ticket_service import TicketFilter, TicketService
from app.services.document_processing_service import DocumentProcessingService
from app.services.gemini_service import ChatTurn, GeminiService, GeminiServiceError
from app.services.rag_service import RAGResponse, RAGService, RAGServiceError

router = APIRouter(prefix="/api")
gemini_service = GeminiService()
rag_service = RAGService(gemini_service=gemini_service)
agent_service = AgentService(gemini_service=gemini_service)
ticket_service = TicketService()


class ChatHistoryMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=4000)

    @field_validator("content")
    @classmethod
    def content_not_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Message content cannot be blank.")
        return cleaned


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=4000)
    history: list[ChatHistoryMessage] = Field(default_factory=list, max_length=12)

    @field_validator("message")
    @classmethod
    def message_not_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Message cannot be blank.")
        return cleaned


class ChatSource(BaseModel):
    source_id: str
    document_id: str
    title: str
    filename: str
    category: str
    page_number: int
    fictional: bool
    similarity: float | None
    distance: float | None
    preview: str
    source_references: list[str]
    used: bool


class ChatResponse(BaseModel):
    response: str
    grounded: bool
    guidance_type: Literal["document-grounded", "general-guidance"]
    retrieved_source_count: int
    sources: list[ChatSource]


class AgentChatRequest(ChatRequest):
    conversation_id: str = Field(min_length=1, max_length=100)


class AgentChatResponse(BaseModel):
    response: str
    conversation_id: str
    grounded: bool
    sources: list[ChatSource]
    agent_activity: list[dict[str, str]]
    tools_executed: list[dict]
    issue_category: str | None = None
    proposed_priority: str | None = None
    target_response_time: str | None = None
    escalation_assessment: dict = Field(default_factory=dict)
    ticket_proposal: dict | None = None
    confirmation_status: str
    error: str | None = None


class AgentConfirmationRequest(BaseModel):
    conversation_id: str = Field(min_length=1, max_length=100)
    proposal_id: str = Field(min_length=1, max_length=100)
    action: Literal["approve", "cancel"]


class TicketStatusUpdate(BaseModel):
    status: str
    note: str | None = Field(default=None, max_length=1000)


def _public_tool_results(results: list[dict]) -> list[dict]:
    """Expose observable tool outcomes without returning full evidence text."""
    public: list[dict] = []
    for item in results:
        name = str(item.get("tool", ""))
        result = item.get("result") or {}
        if not isinstance(result, dict):
            result = {}
        summary: dict = {}
        if name == "search_knowledge_base":
            summary = {
                "count": result.get("count", 0),
                "scope": result.get("scope", "general"),
                "source_ids": [chunk.get("source_id") for chunk in result.get("chunks", []) if chunk.get("source_id")],
            }
        elif name == "classify_issue":
            summary = {key: result.get(key) for key in ("category", "confidence", "reason") if key in result}
        elif name == "extract_business_impact":
            summary = {key: result.get(key) for key in ("affected_users", "essential_work_blocked", "workaround_available", "reported_urgency", "explicit_ticket_request", "business_impact_summary") if key in result}
        elif name == "assess_priority":
            summary = {key: result.get(key) for key in ("priority", "target_response_time", "decision_summary", "missing_information") if key in result}
        elif name == "assess_escalation":
            summary = {key: result.get(key) for key in ("escalation_required", "reason", "recommended_team", "recommended_next_action") if key in result}
        elif name == "prepare_support_ticket":
            summary = {key: result.get(key) for key in ("proposal_id", "status", "priority", "target_response_time") if key in result}
        public.append({"tool": name, "status": item.get("status", "unknown"), "summary": summary})
    return public


@router.post("/chat", response_model=ChatResponse)
def chat(request: ChatRequest) -> ChatResponse:
    """Generate one safe, general IT-support response."""
    history = [ChatTurn(role=turn.role, content=turn.content) for turn in request.history]
    try:
        result: RAGResponse = rag_service.chat(request.message, history)
    except GeminiServiceError as exc:
        status_code = {
            "missing_api_key": 503,
            "invalid_credentials": 502,
            "rate_limited": 429,
            "model_unavailable": 503,
            "upstream_unavailable": 503,
            "network_error": 503,
            "empty_response": 502,
        }.get(exc.code, 502)
        raise HTTPException(status_code=status_code, detail=exc.message) from exc
    except RAGServiceError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return ChatResponse(
        response=result.answer,
        grounded=result.grounded,
        guidance_type="document-grounded" if result.grounded else "general-guidance",
        retrieved_source_count=result.retrieved_count,
        sources=[ChatSource(
            source_id=source.source_id,
            document_id=source.document_id,
            title=source.title,
            filename=source.filename,
            category=source.category,
            page_number=source.page_number,
            fictional=source.fictional,
            similarity=source.similarity,
            distance=source.distance,
            preview=source.preview,
            source_references=list(source.source_references),
            used=source.used,
        ) for source in result.sources],
    )


@router.post("/agent/chat", response_model=AgentChatResponse)
def agent_chat(request: AgentChatRequest) -> AgentChatResponse:
    """Run the bounded LangGraph workflow without changing the legacy chat API."""
    history = [ChatTurn(role=turn.role, content=turn.content) for turn in request.history]
    try:
        state = agent_service.run(request.conversation_id, request.message, history)
    except GeminiServiceError as exc:
        status_code = {"missing_api_key": 503, "invalid_credentials": 502, "rate_limited": 429, "model_unavailable": 503}.get(exc.code, 503)
        raise HTTPException(status_code=status_code, detail=exc.message) from exc
    sources = state.get("source_citations", [])
    return AgentChatResponse(
        response=state.get("final_response", ""), conversation_id=request.conversation_id,
        grounded=any(bool(source.get("used")) for source in sources), sources=[ChatSource(**{key: source.get(key) for key in ("source_id", "document_id", "title", "filename", "category", "page_number", "fictional", "similarity", "distance", "preview", "source_references", "used")}) for source in sources],
        agent_activity=state.get("agent_activity_events", []), tools_executed=_public_tool_results(state.get("tool_execution_results", [])), issue_category=state.get("issue_category"), proposed_priority=state.get("proposed_priority"), target_response_time=state.get("target_response_time"), escalation_assessment=state.get("escalation_assessment", {}), ticket_proposal=state.get("pending_ticket_proposal"), confirmation_status=state.get("confirmation_status", "not_applicable"), error=state.get("error"),
    )


@router.post("/agent/confirm")
def agent_confirm(request: AgentConfirmationRequest) -> dict:
    """Approve or cancel a proposal; approval creates one durable SQLite ticket."""
    try:
        if request.action == "cancel":
            return agent_service.confirm(request.conversation_id, request.proposal_id, request.action)
        return agent_service.approve_with_persistence(request.conversation_id, request.proposal_id, ticket_service.create_from_proposal)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except sqlite3.Error as exc:
        raise HTTPException(status_code=503, detail="Ticket storage is temporarily unavailable.") from exc


@router.get("/tickets")
def list_tickets(priority: str | None = None, status: str | None = None, category: str | None = None, search: str | None = None, page: int = 1, page_size: int = 20, sort: str = "created_at", order: str = "desc") -> dict:
    try:
        return ticket_service.list_tickets(TicketFilter(priority=priority, status=status, category=category, search=search, page=page, page_size=page_size, sort=sort, order=order))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/tickets/stats")
def ticket_stats() -> dict:
    return ticket_service.stats()


@router.get("/tickets/{ticket_id}")
def ticket_detail(ticket_id: str) -> dict:
    ticket = ticket_service.get(ticket_id)
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found.")
    return ticket


@router.patch("/tickets/{ticket_id}/status")
def update_ticket_status(ticket_id: str, request: TicketStatusUpdate) -> dict:
    try:
        return ticket_service.update_status(ticket_id, request.status, request.note)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get("/tickets/{ticket_id}/history")
def ticket_history(ticket_id: str) -> list[dict]:
    if not ticket_service.get(ticket_id):
        raise HTTPException(status_code=404, detail="Ticket not found.")
    return ticket_service.history(ticket_id)


@router.get("/knowledge-base/documents")
def knowledge_base_documents() -> list[dict]:
    """List documents included in the most recent local index."""
    return ChromaService().list_documents()


@router.get("/knowledge-base/stats")
def knowledge_base_stats() -> dict:
    """Return actual local index statistics without loading the embedding model."""
    return ChromaService().stats()


@router.post("/knowledge-base/reindex")
def knowledge_base_reindex() -> dict:
    """Re-index local PDFs; development-only until authentication exists."""
    try:
        processor = DocumentProcessingService()
        documents, processing_issues = processor.process_all()
        issues = [{"filename": issue.filename, "message": issue.message} for issue in processing_issues]
        stats = ChromaService().index(documents, issues)
    except Exception as exc:
        raise HTTPException(status_code=503, detail="The local knowledge base could not be reindexed.") from exc
    return {"status": "indexed", "stats": stats, "issues": issues}


@router.get("/health")
def health_check() -> dict[str, str]:
    """Return a lightweight readiness response for local development."""
    return {"status": "ok", "service": "resolveai-backend"}

