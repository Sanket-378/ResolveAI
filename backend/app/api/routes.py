import sqlite3
import logging
import re
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, Field, field_validator

from app.services.chroma_service import ChromaService
from app.services.agent_graph import AgentService
from app.services.agent_models import TicketProposal
from app.services.ticket_service import TicketFilter, TicketService
from app.services.document_processing_service import DocumentProcessingService
from app.services.gemini_service import ChatTurn, GeminiService, GeminiServiceError
from app.services.rag_service import RAGResponse, RAGService, RAGServiceError
from app.core.config import get_settings
from app.core.diagnostics import logger as diagnostics_logger, sanitize
from app.services.auth_service import AuthenticatedUser, access_token_for, clear_auth_cookies, create_demo_user, create_user, csrf_token, current_user, get_user_by_email, list_users, require_csrf, set_auth_cookies, verify_password
from app.services.security import RateLimitExceeded, client_ip, logger, request_limiter

router = APIRouter(prefix="/api")
security_logger = logging.getLogger("resolveai.audit")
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


class RegisterRequest(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    email: str = Field(min_length=5, max_length=254)
    password: str = Field(min_length=10, max_length=128)

    @field_validator("email")
    @classmethod
    def valid_email(cls, value: str) -> str:
        value = value.strip().casefold()
        if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", value):
            raise ValueError("Enter a valid email address.")
        return value


class LoginRequest(BaseModel):
    email: str = Field(min_length=5, max_length=254)
    password: str = Field(min_length=1, max_length=128)


def _rate_limit(key: str, limit: int, window: int) -> None:
    try:
        request_limiter.check(key, limit, window)
    except RateLimitExceeded as exc:
        security_logger.warning("rate_limit_exceeded key=%s", key.split(":", 1)[0])
        raise HTTPException(status_code=429, detail="Too many requests. Please try again later.", headers={"Retry-After": str(exc.retry_after)}) from exc


def _enforce_ai_limit(request: Request, user: AuthenticatedUser) -> None:
    settings = get_settings()
    prefix = f"ai:{user.id}"
    per_minute = settings.demo_ai_per_minute if user.is_demo else settings.employee_ai_per_minute
    per_day = settings.demo_ai_per_day if user.is_demo else settings.employee_ai_per_day
    _rate_limit(f"{prefix}:minute", per_minute, 60)
    _rate_limit(f"{prefix}:day", per_day, 86400)


@router.post("/auth/register")
def register(request: RegisterRequest, response: Response, http_request: Request) -> dict:
    settings = get_settings()
    _rate_limit(f"register:{client_ip(http_request)}", settings.registration_rate_limit, settings.registration_rate_window_seconds)
    try:
        user = create_user(request.full_name, request.email, request.password, settings=settings)
    except ValueError as exc:
        security_logger.warning("registration_failed reason=validation")
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    csrf = set_auth_cookies(response, user, settings)
    security_logger.info("registration_success user_id=%s", user.id)
    return {"user": user.public(), "csrf_token": csrf, "access_token": access_token_for(user, settings)}


@router.post("/auth/login")
def login(request: LoginRequest, response: Response, http_request: Request) -> dict:
    settings = get_settings()
    _rate_limit(f"login:{client_ip(http_request)}", settings.login_rate_limit, settings.login_rate_window_seconds)
    user, password_hash = get_user_by_email(request.email, settings)
    if not user or not password_hash or not verify_password(request.password, password_hash) or user.account_status != "ACTIVE":
        security_logger.warning("login_failed")
        raise HTTPException(status_code=401, detail="Email or password is incorrect.")
    csrf = set_auth_cookies(response, user, settings)
    security_logger.info("login_success user_id=%s", user.id)
    return {"user": user.public(), "csrf_token": csrf, "access_token": access_token_for(user, settings)}


@router.post("/auth/demo")
def demo_login(response: Response, http_request: Request) -> dict:
    settings = get_settings()
    if not settings.demo_enabled:
        raise HTTPException(status_code=404, detail="Demo access is disabled.")
    _rate_limit(f"demo:{client_ip(http_request)}", settings.demo_rate_limit, settings.demo_rate_window_seconds)
    user, _ = create_demo_user(settings)
    csrf = set_auth_cookies(response, user, settings)
    security_logger.info("demo_session_created user_id=%s", user.id)
    return {"user": user.public(), "expires_at": user.expires_at, "csrf_token": csrf, "access_token": access_token_for(user, settings)}


@router.get("/auth/me")
def auth_me(request: Request, user: AuthenticatedUser = Depends(current_user)) -> dict:
    return {"user": user.public(), "csrf_token": csrf_token(request)}


@router.post("/auth/logout")
def logout(response: Response) -> dict:
    clear_auth_cookies(response)
    return {"status": "signed_out"}


@router.get("/admin/users")
def admin_users(user: AuthenticatedUser = Depends(current_user)) -> list[dict]:
    if not user.is_admin:
        raise HTTPException(status_code=403, detail="Administrator access is required.")
    security_logger.info("admin_users_view user_id=%s", user.id)
    return list_users()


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
def chat(request: ChatRequest, http_request: Request, user: AuthenticatedUser = Depends(current_user), _csrf: None = Depends(require_csrf)) -> ChatResponse:
    """Generate one safe, general IT-support response."""
    _enforce_ai_limit(http_request, user)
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
            "quota_exceeded": 429,
            "provider_quota": 429,
            "invalid_request": 502,
            "invalid_tool_declaration": 502,
            "malformed_response": 502,
            "timeout": 503,
        }.get(exc.code, 502)
        raise HTTPException(status_code=status_code, detail=exc.message, headers={"Retry-After": "60"} if status_code == 429 else None) from exc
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
def agent_chat(request: AgentChatRequest, http_request: Request, user: AuthenticatedUser = Depends(current_user), _csrf: None = Depends(require_csrf)) -> AgentChatResponse:
    """Run the bounded LangGraph workflow without changing the legacy chat API."""
    _enforce_ai_limit(http_request, user)
    history = [ChatTurn(role=turn.role, content=turn.content) for turn in request.history]
    diagnostics_logger.info("agent_route_start conversation_id=%s user_id=%s", request.conversation_id, user.id)
    try:
        state = agent_service.run(request.conversation_id, request.message, history, owner_id=user.id)
    except ValueError as exc:
        raise HTTPException(status_code=403, detail=str(exc)) from exc
    except GeminiServiceError as exc:
        diagnostics_logger.error("agent_route_gemini_failure conversation_id=%s user_id=%s error_code=%s exception=%r", request.conversation_id, user.id, exc.code, sanitize(exc))
        status_code = {"missing_api_key": 503, "invalid_credentials": 502, "rate_limited": 429, "quota_exceeded": 429, "provider_quota": 429, "invalid_request": 502, "invalid_tool_declaration": 502, "malformed_response": 502, "timeout": 503, "model_unavailable": 503}.get(exc.code, 503)
        raise HTTPException(status_code=status_code, detail=exc.message, headers={"Retry-After": "60"} if status_code == 429 else None) from exc
    sources = state.get("source_citations", [])
    response = AgentChatResponse(
        response=state.get("final_response", ""), conversation_id=request.conversation_id,
        grounded=any(bool(source.get("used")) for source in sources), sources=[ChatSource(**{key: source.get(key) for key in ("source_id", "document_id", "title", "filename", "category", "page_number", "fictional", "similarity", "distance", "preview", "source_references", "used")}) for source in sources],
        agent_activity=state.get("agent_activity_events", []), tools_executed=_public_tool_results(state.get("tool_execution_results", [])), issue_category=state.get("issue_category"), proposed_priority=state.get("proposed_priority"), target_response_time=state.get("target_response_time"), escalation_assessment=state.get("escalation_assessment", {}), ticket_proposal=state.get("pending_ticket_proposal"), confirmation_status=state.get("confirmation_status", "not_applicable"), error=state.get("error"),
    )
    diagnostics_logger.info("agent_route_complete conversation_id=%s user_id=%s status=200 grounded=%s", request.conversation_id, user.id, response.grounded)
    return response


@router.post("/agent/confirm")
def agent_confirm(request: AgentConfirmationRequest, user: AuthenticatedUser = Depends(current_user), _csrf: None = Depends(require_csrf)) -> dict:
    """Approve or cancel a proposal; approval creates one durable SQLite ticket."""
    try:
        if request.action == "cancel":
            return agent_service.confirm(request.conversation_id, request.proposal_id, request.action, owner_id=user.id)
        return agent_service.approve_with_persistence(request.conversation_id, request.proposal_id, lambda proposal: ticket_service.create_from_proposal(proposal, owner_id=user.id), owner_id=user.id)
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except sqlite3.Error as exc:
        raise HTTPException(status_code=503, detail="Ticket storage is temporarily unavailable.") from exc


@router.get("/tickets")
def list_tickets(priority: str | None = None, status: str | None = None, category: str | None = None, search: str | None = None, page: int = 1, page_size: int = 20, sort: str = "created_at", order: str = "desc", user: AuthenticatedUser = Depends(current_user)) -> dict:
    try:
        return ticket_service.list_tickets(TicketFilter(priority=priority, status=status, category=category, search=search, page=page, page_size=page_size, sort=sort, order=order), owner_id=user.id, admin=user.is_admin)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@router.get("/tickets/stats")
def ticket_stats(user: AuthenticatedUser = Depends(current_user)) -> dict:
    return ticket_service.stats(owner_id=user.id, admin=user.is_admin)


@router.get("/tickets/{ticket_id}")
def ticket_detail(ticket_id: str, user: AuthenticatedUser = Depends(current_user)) -> dict:
    ticket = ticket_service.get(ticket_id, owner_id=user.id, admin=user.is_admin)
    if not ticket:
        raise HTTPException(status_code=404, detail="Ticket not found.")
    return ticket


@router.patch("/tickets/{ticket_id}/status")
def update_ticket_status(ticket_id: str, request: TicketStatusUpdate, user: AuthenticatedUser = Depends(current_user), _csrf: None = Depends(require_csrf)) -> dict:
    if not user.is_admin:
        raise HTTPException(status_code=403, detail="Only administrators can update ticket status.")
    try:
        return ticket_service.update_status(ticket_id, request.status, request.note, owner_id=user.id, admin=True)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.get("/tickets/{ticket_id}/history")
def ticket_history(ticket_id: str, user: AuthenticatedUser = Depends(current_user)) -> list[dict]:
    if not ticket_service.get(ticket_id, owner_id=user.id, admin=user.is_admin):
        raise HTTPException(status_code=404, detail="Ticket not found.")
    return ticket_service.history(ticket_id, owner_id=user.id, admin=user.is_admin)


@router.get("/knowledge-base/documents")
def knowledge_base_documents(user: AuthenticatedUser = Depends(current_user)) -> list[dict]:
    """List documents included in the most recent local index."""
    return ChromaService().list_documents()


@router.get("/knowledge-base/stats")
def knowledge_base_stats(user: AuthenticatedUser = Depends(current_user)) -> dict:
    """Return actual local index statistics without loading the embedding model."""
    return ChromaService().stats()


@router.post("/knowledge-base/reindex")
def knowledge_base_reindex(user: AuthenticatedUser = Depends(current_user), _csrf: None = Depends(require_csrf)) -> dict:
    """Re-index local PDFs; development-only until authentication exists."""
    if not user.is_admin:
        raise HTTPException(status_code=403, detail="Only administrators can reindex the knowledge base.")
    security_logger.info("admin_reindex_started user_id=%s", user.id)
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

