"""Offline retrieval evaluation for the preserved local knowledge base.

This evaluates evidence retrieval without calling Gemini, so it is repeatable,
does not consume API quota, and never prints secrets. ``--baseline`` uses the
old semantic-only query behavior; the default evaluates hybrid RRF retrieval.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path

BACKEND_ROOT = Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.services.chroma_service import ChromaService, RetrievedChunk
from app.services.rag_service import ChatTurn, RAGService


@dataclass(frozen=True)
class Case:
    name: str
    question: str
    expected_titles: tuple[str, ...]
    answer_terms: tuple[str, ...] = ()
    history: tuple[ChatTurn, ...] = ()
    expect_no_evidence: bool = False
    expected_pages: tuple[int, ...] = ()


CASES = (
    Case("critical SLA", "What is the response time for a critical support ticket?", ("Ticket Priority Guidelines",), ("15 minutes",), expected_pages=(1,)),
    Case("high SLA", "What is the response time for a high-priority support ticket?", ("Ticket Priority Guidelines",), ("1 hour",), expected_pages=(1,)),
    Case("all priorities", "What are the four ticket priority levels and their response times?", ("Ticket Priority Guidelines",), ("15 minutes", "1 hour", "4 hours", "24 hours"), expected_pages=(1,)),
    Case("VPN", "My VPN keeps disconnecting. How can I fix it?", ("VPN Troubleshooting",)),
    Case("Wi-Fi", "My Wi-Fi cannot connect to the office network.", ("Wi-Fi Connectivity",)),
    Case("printer", "My printer is not printing.", ("Printer Troubleshooting",)),
    Case("slow computer", "My computer is running very slowly.", ("Slow Computer Fixes",)),
    Case("Outlook", "Outlook is not syncing my email.", ("Outlook Email Issues",)),
    Case("Teams", "Microsoft Teams calls are failing.", ("Microsoft Teams Issues",)),
    Case("password reset", "What is our company's password reset policy?", ("Password Reset Policy",)),
    Case("escalation", "What is our company's ticket escalation policy?", ("Ticket Escalation Policy",)),
    Case("onboarding", "What should a new employee do for IT onboarding?", ("Employee IT Onboarding",)),
    Case("unknown policy", "What is our company's annual leave policy?", (), expect_no_evidence=True),
    Case("ambiguous follow-up", "What about the response time?", ("Ticket Priority Guidelines",), history=(ChatTurn("user", "How are ticket priorities defined?"),)),
    Case("topic switch", "My VPN keeps disconnecting. How can I fix it?", ("VPN Troubleshooting",), history=(ChatTurn("user", "What are the ticket priority levels?"), ChatTurn("assistant", "Critical, High, Medium, and Low."))),
    Case("Windows startup", "Windows will not boot after an update.", ("Windows Troubleshooting",), expected_pages=(1,)),
    Case("Windows work", "How can I troubleshoot a Windows application that is not responding?", ("Windows Troubleshooting",)),
    Case("browser login", "My browser is stuck in a login loop.", ("Browser Troubleshooting",), expected_pages=(1,)),
    Case("company policy", "What does the company IT policy cover?", ("Company IT Policy",), expected_pages=(1,)),
    Case("critical outage", "Our company VPN is down for all employees and internal applications are unreachable.", ("VPN Troubleshooting", "Ticket Priority Guidelines", "Ticket Escalation Policy")),
    Case("high login impact", "I cannot log in and cannot perform essential work with no workaround.", ("Password Reset Policy", "Ticket Priority Guidelines")),
    Case("medium printer workaround", "The office printer is unavailable, but another printer is available.", ("Printer Troubleshooting", "Ticket Priority Guidelines")),
    Case("low software request", "Approved software installation needs administrator permission, but my regular work is unaffected.", ("Software Installation", "Ticket Priority Guidelines")),
    Case("unknown HR policy", "What is our company's annual leave policy?", (), expect_no_evidence=True),
    Case("unknown procurement", "What is the company's travel reimbursement policy?", (), expect_no_evidence=True),
)


def old_query(case: Case) -> str:
    return "\n".join([turn.content for turn in case.history[-4:]] + [case.question])


def title_hit(chunks: list[RetrievedChunk], expected: tuple[str, ...]) -> bool:
    return any(any(title.lower() in chunk.title.lower() for title in expected) for chunk in chunks)


def page_hit(chunks: list[RetrievedChunk], expected_titles: tuple[str, ...], expected_pages: tuple[int, ...]) -> bool:
    return any(any(title.lower() in chunk.title.lower() for title in expected_titles) and chunk.page_number in expected_pages for chunk in chunks)


def evaluate(baseline: bool) -> dict:
    chroma = ChromaService()
    rag = RAGService(chroma_service=chroma)
    rows = []
    for case in CASES:
        query = old_query(case) if baseline else rag._retrieval_query(case.question, list(case.history))
        chunks = chroma.retrieve_semantic_only(query) if baseline else chroma.retrieve(query)
        rank = next((index for index, chunk in enumerate(chunks, 1) if title_hit([chunk], case.expected_titles)), None)
        evidence = " ".join(chunk.text.lower() for chunk in chunks)
        answer_correct = all(term.lower() in evidence for term in case.answer_terms) if case.answer_terms else (bool(chunks) != case.expect_no_evidence)
        document_correct = title_hit(chunks, case.expected_titles) if case.expected_titles else not chunks if case.expect_no_evidence else bool(chunks)
        page_correct = page_hit(chunks, case.expected_titles, case.expected_pages) if case.expected_pages else None
        rows.append({"name": case.name, "top": [(chunk.title, chunk.page_number) for chunk in chunks[:5]], "rank": rank, "hit5": rank is not None, "document_correct": document_correct, "page_correct": page_correct, "answer_correct": answer_correct, "citation_valid": all(bool(chunk.source_id) and chunk.page_number > 0 for chunk in chunks), "appropriate_fallback": (not chunks) if case.expect_no_evidence else True})
    hit1 = sum(row["rank"] == 1 for row in rows) / len(rows)
    hit5 = sum(row["hit5"] for row in rows) / len(rows)
    mrr = sum((1 / row["rank"]) if row["rank"] else 0 for row in rows) / len(rows)
    page_rows = [row for row in rows if row["page_correct"] is not None]
    return {"mode": "baseline" if baseline else "hybrid_rrf", "cases": len(rows), "hit_at_1": round(hit1, 4), "hit_at_5": round(hit5, 4), "mrr": round(mrr, 4), "correct_document_retrieval": round(sum(row["document_correct"] for row in rows) / len(rows), 4), "correct_page_retrieval": round(sum(row["page_correct"] for row in page_rows) / len(page_rows), 4) if page_rows else None, "answer_grounding_proxy": round(sum(row["answer_correct"] for row in rows) / len(rows), 4), "citation_validity": round(sum(row["citation_valid"] for row in rows) / len(rows), 4), "appropriate_fallback": round(sum(row["appropriate_fallback"] for row in rows) / len(rows), 4), "details": rows}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--baseline", action="store_true")
    args = parser.parse_args()
    print(json.dumps(evaluate(args.baseline), indent=2))
