"""Typed state and validated payloads for the ResolveAI agent graph."""

from __future__ import annotations

from typing import Any, TypedDict

from pydantic import BaseModel, Field


class AgentActivity(BaseModel):
    event: str
    label: str
    detail: str = ""


class ToolExecution(BaseModel):
    tool: str
    status: str
    result: dict[str, Any] = Field(default_factory=dict)


class BusinessImpact(BaseModel):
    affected_service_or_device: str | None = None
    issue_description: str
    affected_users: str | None = None
    essential_work_blocked: bool | None = None
    workaround_available: bool | None = None
    reported_urgency: str | None = None
    troubleshooting_attempted: list[str] = Field(default_factory=list)
    explicit_ticket_request: bool = False
    business_impact_summary: str = ""


class TicketProposal(BaseModel):
    proposal_id: str
    conversation_id: str
    status: str = "awaiting_confirmation"
    title: str
    description: str
    category: str
    priority: str
    target_response_time: str | None = None
    business_impact: str
    escalation_required: bool
    escalation_reason: str
    recommended_team: str | None = None
    troubleshooting_attempted: list[str] = Field(default_factory=list)
    citations: list[dict[str, Any]] = Field(default_factory=list)
    ticket_id: str | None = None
    owner_id: int | None = None


class AgentState(TypedDict, total=False):
    conversation_id: str
    messages: list[dict[str, str]]
    current_request: str
    user_intent: str
    issue_category: str
    issue_description: str
    business_impact: str
    affected_users: str
    essential_work_blocked: bool | None
    workaround_available: bool | None
    reported_urgency: str | None
    troubleshooting_attempted: list[str]
    explicit_ticket_request: bool
    retrieved_evidence: list[dict[str, Any]]
    source_citations: list[dict[str, Any]]
    proposed_priority: str | None
    target_response_time: str | None
    escalation_assessment: dict[str, Any]
    tool_execution_results: list[dict[str, Any]]
    pending_ticket_proposal: dict[str, Any] | None
    confirmation_status: str
    agent_activity_events: list[dict[str, str]]
    final_response: str
    error: str | None
    selected_tools: list[str]
    iteration_count: int
    clarification_required: bool
    owner_id: int | None
    gemini_error_code: str | None
