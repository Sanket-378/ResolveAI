"""Validated agent tools. Tools are deliberately side-effect free in Phase 6."""

from __future__ import annotations

import re
from typing import Any, Literal
from uuid import uuid4

from langchain_core.tools import StructuredTool
from pydantic import BaseModel, Field

from app.services.chroma_service import ChromaService
from app.services.agent_models import TicketProposal


class SearchKnowledgeBaseInput(BaseModel):
    query: str = Field(min_length=1, max_length=4000)
    scope: Literal["general", "technical", "priority_policy", "escalation_policy"] = "general"


class ClassifyIssueInput(BaseModel):
    issue_description: str = Field(min_length=1, max_length=4000)


class ExtractBusinessImpactInput(BaseModel):
    conversation_context: str = Field(min_length=1, max_length=8000)


class AssessPriorityInput(BaseModel):
    issue_description: str = Field(min_length=1, max_length=4000)
    business_impact: str = Field(default="", max_length=2000)
    affected_users: str = Field(default="", max_length=500)
    evidence: list[dict[str, Any]] = Field(default_factory=list, max_length=15)
    essential_work_blocked: bool | None = None
    workaround_available: bool | None = None
    reported_urgency: str | None = None


class AssessEscalationInput(BaseModel):
    issue_description: str = Field(min_length=1, max_length=4000)
    business_impact: str = Field(default="", max_length=2000)
    evidence: list[dict[str, Any]] = Field(default_factory=list, max_length=15)


class PrepareTicketInput(BaseModel):
    conversation_id: str = Field(min_length=1, max_length=100)
    issue_description: str = Field(min_length=1, max_length=4000)
    category: str = Field(default="general IT support", max_length=100)
    priority: str = Field(default="Medium", max_length=20)
    business_impact: str = Field(default="Not yet reported", max_length=2000)
    target_response_time: str | None = Field(default=None, max_length=100)
    escalation: dict[str, Any] = Field(default_factory=dict)
    troubleshooting_attempted: list[str] = Field(default_factory=list, max_length=20)
    citations: list[dict[str, Any]] = Field(default_factory=list, max_length=15)


_CHROMA = ChromaService()


def _source_dict(chunk: Any) -> dict[str, Any]:
    return {
        "source_id": chunk.source_id,
        "document_id": chunk.document_id,
        "title": chunk.title,
        "filename": chunk.filename,
        "category": chunk.category,
        "page_number": chunk.page_number,
        "fictional": chunk.fictional,
        "similarity": chunk.similarity,
        "distance": chunk.distance,
        "preview": chunk.text[:320],
        "source_references": list(chunk.source_references),
        "used": False,
    }


def _search_knowledge_base(query: str, scope: Literal["general", "technical", "priority_policy", "escalation_policy"] = "general") -> dict[str, Any]:
    targeted_query = query
    title_filter = None
    if scope == "priority_policy":
        targeted_query += " Ticket Priority Guidelines Critical High Medium Low target response time"
        title_filter = "ticket priority guidelines"
    elif scope == "escalation_policy":
        targeted_query += " Ticket Escalation Policy escalation incident lead service owner"
        title_filter = "ticket escalation policy"
    try:
        chunks = _CHROMA.retrieve(targeted_query, k=15)
    except TypeError:
        chunks = _CHROMA.retrieve(targeted_query)
    if title_filter:
        focused = [chunk for chunk in chunks if title_filter in chunk.title.lower()]
        chunks = focused or chunks
    return {"query": targeted_query, "scope": scope, "chunks": [_source_dict(chunk) | {"text": chunk.text} for chunk in chunks], "count": len(chunks)}


def _classify_issue(issue_description: str) -> dict[str, Any]:
    text = issue_description.lower()
    rules = (
        ("network and connectivity", ("vpn", "wi-fi", "wifi", "internet", "network", "dns", "disconnect")),
        ("email and communication", ("outlook", "email", "mail", "teams", "meeting", "call")),
        ("account and authentication", ("password", "login", "log in", "sign in", "account", "mfa")),
        ("software", ("install", "installer", "application", "app", "crash", "software", "administrator permission", "admin permission")),
        ("hardware", ("physical damage", "broken screen", "keyboard", "monitor", "printer hardware", "printer is physically")),
        ("operating system", ("windows", "linux", "boot", "system update")),
        ("security", ("phishing", "malware", "suspicious", "security", "antivirus", "firewall")),
    )
    for category, keywords in rules:
        if any(keyword in text for keyword in keywords):
            return {"category": category, "confidence": 0.85, "reason": f"Matched reported terms for {category}."}
    return {"category": "general IT support", "confidence": 0.35, "reason": "The request does not identify a specific supported category."}


def _extract_business_impact(conversation_context: str) -> dict[str, Any]:
    text = conversation_context.strip()
    lower = text.lower()
    blocked = None
    if any(phrase in lower for phrase in ("cannot perform", "can't perform", "unable to work", "cannot work", "blocked from working")):
        blocked = True
    elif any(phrase in lower for phrase in ("continue my regular work", "regular work is unaffected", "can continue working", "not urgent", "non-urgent")):
        blocked = False
    workaround = True if any(phrase in lower for phrase in ("workaround", "another printer", "alternative printer", "temporary workaround", "can use another")) else None
    users = "company-wide / all employees" if any(phrase in lower for phrase in ("all employees", "everyone", "nobody", "company-wide")) else ("requesting employee" if blocked is not None else None)
    urgency = "not urgent" if any(phrase in lower for phrase in ("not urgent", "non-urgent", "no rush")) else None
    ticket_requested = any(phrase in lower for phrase in ("prepare a support ticket", "create a support ticket", "open a ticket", "raise a ticket"))
    service = next((candidate for candidate in ("vpn", "printer", "outlook", "email", "microsoft teams", "visual studio code", "vs code", "wi-fi", "wifi") if candidate in lower), None)
    summary = []
    if blocked is False: summary.append("Regular work is unaffected.")
    if blocked is True: summary.append("Essential work is blocked.")
    if workaround: summary.append("A workaround is available.")
    if users: summary.append(f"Affected scope: {users}.")
    if urgency: summary.append("The requester reports that this is not urgent.")
    return {"affected_service_or_device": service, "issue_description": text, "affected_users": users, "essential_work_blocked": blocked, "workaround_available": workaround, "reported_urgency": urgency, "troubleshooting_attempted": [], "explicit_ticket_request": ticket_requested, "business_impact_summary": " ".join(summary)}


def _policy_text(evidence: list[dict[str, Any]]) -> str:
    return "\n".join(str(item.get("text", item.get("preview", ""))) for item in evidence)


def _assess_priority(issue_description: str, business_impact: str, affected_users: str, evidence: list[dict[str, Any]], essential_work_blocked: bool | None = None, workaround_available: bool | None = None, reported_urgency: str | None = None) -> dict[str, Any]:
    text = f"{issue_description} {business_impact} {affected_users}".lower()
    policy_evidence = [item for item in evidence if "ticket priority guidelines" in str(item.get("title", "")).lower()]
    targeted = []
    if not policy_evidence:
        targeted = _search_knowledge_base(issue_description, "priority_policy")["chunks"]
        policy_evidence = [item for item in targeted if "ticket priority guidelines" in str(item.get("title", "")).lower()]
    if not policy_evidence:
        return {"priority": None, "target_response_time": None, "business_impact": business_impact, "supporting_evidence": [], "decision_summary": "The priority policy was unavailable after targeted retrieval.", "missing_information": ["priority policy evidence"], "targeted_retrieval": targeted}
    if essential_work_blocked is None and not business_impact.strip():
        return {"priority": None, "target_response_time": None, "business_impact": business_impact, "supporting_evidence": policy_evidence[:3], "decision_summary": "Reported business impact is needed to propose a priority.", "missing_information": ["reported business impact"], "targeted_retrieval": targeted}
    if any(term in text for term in ("company-wide", "all employees", "everyone", "nobody")):
        priority = "Critical"
    elif essential_work_blocked is True or any(term in text for term in ("cannot perform", "unable to work", "essential work")):
        priority = "High"
    elif workaround_available is True or any(term in text for term in ("workaround", "another printer", "partial")):
        priority = "Medium"
    elif essential_work_blocked is False or workaround_available is False or reported_urgency == "not urgent" or "not urgent" in text:
        priority = "Low"
    else:
        return {"priority": None, "target_response_time": None, "business_impact": business_impact, "supporting_evidence": policy_evidence[:3], "decision_summary": "Reported business impact is not sufficient to propose a priority.", "missing_information": ["whether essential work is blocked or a workaround exists"], "targeted_retrieval": targeted}
    match = re.search(rf"{priority}.*?(\d+\s+(?:minutes?|hours?))", _policy_text(policy_evidence), flags=re.IGNORECASE | re.DOTALL)
    target = match.group(1) if match else None
    if not target:
        return {"priority": None, "target_response_time": None, "business_impact": business_impact, "supporting_evidence": policy_evidence[:3], "decision_summary": "The policy did not contain a validated response target.", "missing_information": ["response target in priority policy"], "targeted_retrieval": targeted}
    return {"priority": priority, "target_response_time": target, "business_impact": business_impact or "Impact captured from the user's report.", "supporting_evidence": policy_evidence[:3], "decision_summary": f"Proposed {priority} priority using retrieved policy evidence; target is the initial human response, not resolution.", "missing_information": [], "targeted_retrieval": targeted}


def _assess_escalation(issue_description: str, business_impact: str, evidence: list[dict[str, Any]]) -> dict[str, Any]:
    text = f"{issue_description} {business_impact}".lower()
    policy_sources = [item for item in evidence if "escalation" in str(item.get("title", "")).lower()]
    targeted = []
    if not policy_sources:
        targeted = _search_knowledge_base(issue_description, "escalation_policy")["chunks"]
        policy_sources = [item for item in targeted if "escalation" in str(item.get("title", "")).lower()]
    required = any(term in text for term in ("all employees", "company-wide", "nobody", "security incident", "cannot work", "essential work"))
    reason = "The reported scope or business impact matches escalation conditions." if required else "No escalation trigger is established from the reported impact."
    return {"escalation_required": required, "reason": reason, "recommended_team": "incident lead and service owner" if required else None, "supporting_citations": policy_sources[:3], "recommended_next_action": "Prepare a ticket proposal after confirmation." if required else "Continue documented troubleshooting and reassess if impact grows.", "targeted_retrieval": targeted}


def _prepare_support_ticket(conversation_id: str, issue_description: str, category: str, priority: str, business_impact: str, target_response_time: str | None, escalation: dict[str, Any], troubleshooting_attempted: list[str], citations: list[dict[str, Any]]) -> dict[str, Any]:
    proposal = TicketProposal(
        proposal_id=f"proposal-{uuid4().hex}", conversation_id=conversation_id, title=f"IT support: {issue_description[:80]}", description=issue_description, category=category, priority=priority, target_response_time=target_response_time, business_impact=business_impact, escalation_required=bool(escalation.get("escalation_required", False)), escalation_reason=str(escalation.get("reason", "")), recommended_team=escalation.get("recommended_team"), troubleshooting_attempted=troubleshooting_attempted, citations=citations,
    )
    return proposal.model_dump()


def build_tools() -> dict[str, StructuredTool]:
    return {
        "search_knowledge_base": StructuredTool.from_function(func=_search_knowledge_base, name="search_knowledge_base", description="Search the local technical and fictional company-policy knowledge base. Use before making company-specific claims. Returns full chunk text internally plus short display previews.", args_schema=SearchKnowledgeBaseInput),
        "classify_issue": StructuredTool.from_function(func=_classify_issue, name="classify_issue", description="Classify a reported IT incident into a supported category. Do not use for a self-contained informational or company-policy question.", args_schema=ClassifyIssueInput),
        "extract_business_impact": StructuredTool.from_function(func=_extract_business_impact, name="extract_business_impact", description="Extract explicit business impact, affected scope, urgency, workarounds, attempted steps, and ticket request from the current conversation. Never invent missing details.", args_schema=ExtractBusinessImpactInput),
        "assess_priority": StructuredTool.from_function(func=_assess_priority, name="assess_priority", description="Assess proposed ticket priority using retrieved policy evidence and reported impact. Never invent missing impact.", args_schema=AssessPriorityInput),
        "assess_escalation": StructuredTool.from_function(func=_assess_escalation, name="assess_escalation", description="Assess whether the reported issue meets documented escalation conditions.", args_schema=AssessEscalationInput),
        "prepare_support_ticket": StructuredTool.from_function(func=_prepare_support_ticket, name="prepare_support_ticket", description="Prepare, but do not submit, a ticket proposal awaiting explicit user confirmation.", args_schema=PrepareTicketInput),
    }
