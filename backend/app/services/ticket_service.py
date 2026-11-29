"""Validated, transactional ticket persistence and status management."""

from __future__ import annotations

import json
import logging
import sqlite3
from datetime import datetime, timezone
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.core.config import Settings, get_settings
from app.services.database import connect, initialize_database


audit_logger = logging.getLogger("resolveai.audit")


STATUSES = ("Open", "In Progress", "Pending", "Resolved", "Closed")
TRANSITIONS = {
    "Open": {"In Progress"},
    "In Progress": {"Pending", "Resolved"},
    "Pending": {"In Progress", "Resolved"},
    "Resolved": {"Closed", "In Progress"},
    "Closed": set(),
}


class TicketFilter(BaseModel):
    priority: Literal["Critical", "High", "Medium", "Low"] | None = None
    status: Literal["Open", "In Progress", "Pending", "Resolved", "Closed"] | None = None
    category: str | None = None
    search: str | None = Field(default=None, max_length=200)
    page: int = Field(default=1, ge=1)
    page_size: int = Field(default=20, ge=1, le=100)
    sort: str = "created_at"
    order: str = "desc"


class TicketService:
    def __init__(self, settings: Settings | None = None):
        self.settings = settings or get_settings()
        initialize_database(self.settings)

    @staticmethod
    def _now() -> str:
        return datetime.now(timezone.utc).isoformat()

    @staticmethod
    def _decode(row: sqlite3.Row) -> dict[str, Any]:
        item = dict(row)
        for key in ("troubleshooting_steps", "supporting_citations"):
            item[key] = json.loads(item[key] or "[]")
        item["escalation_required"] = bool(item["escalation_required"])
        return item

    def create_from_proposal(self, proposal: dict[str, Any], owner_id: int | None = None) -> dict[str, Any]:
        required = ("proposal_id", "conversation_id", "title", "description", "category", "priority", "business_impact")
        if any(not str(proposal.get(field, "")).strip() for field in required):
            raise ValueError("The ticket proposal is incomplete.")
        if proposal.get("priority") not in {"Critical", "High", "Medium", "Low"}:
            raise ValueError("The ticket proposal has an invalid priority.")
        connection = connect(self.settings)
        try:
            connection.execute("BEGIN IMMEDIATE")
            existing = connection.execute("SELECT * FROM tickets WHERE proposal_id = ?", (proposal["proposal_id"],)).fetchone()
            if existing:
                connection.commit()
                return self._decode(existing)
            now = self._now()
            cursor = connection.execute(
                """INSERT INTO tickets (ticket_id, proposal_id, conversation_id, title, issue_description, category, priority, business_impact, target_response_time, escalation_required, support_team, troubleshooting_steps, supporting_citations, status, created_at, updated_at, owner_user_id) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                ("PENDING", proposal["proposal_id"], proposal["conversation_id"], proposal["title"], proposal["description"], proposal["category"], proposal["priority"], proposal["business_impact"], proposal.get("target_response_time"), int(bool(proposal.get("escalation_required"))), proposal.get("recommended_team"), json.dumps(proposal.get("troubleshooting_attempted", [])), json.dumps(proposal.get("citations", [])), "Open", now, now, owner_id if owner_id is not None else proposal.get("owner_id")),
            )
            ticket_id = f"RES-{cursor.lastrowid:04d}"
            connection.execute("UPDATE tickets SET ticket_id = ? WHERE id = ?", (ticket_id, cursor.lastrowid))
            connection.execute("INSERT INTO ticket_history (ticket_row_id, event_type, previous_status, new_status, event_description, created_at) VALUES (?, ?, ?, ?, ?, ?)", (cursor.lastrowid, "created", None, "Open", "Ticket created after explicit proposal approval.", now))
            row = connection.execute("SELECT * FROM tickets WHERE id = ?", (cursor.lastrowid,)).fetchone()
            connection.commit()
            audit_logger.info("ticket_created ticket_id=%s owner_id=%s", row["ticket_id"], owner_id if owner_id is not None else proposal.get("owner_id"))
            return self._decode(row)
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()

    def list_tickets(self, filters: TicketFilter, owner_id: int | None = None, admin: bool = False) -> dict[str, Any]:
        clauses: list[str] = []
        values: list[Any] = []
        if owner_id is not None and not admin:
            clauses.append("owner_user_id = ?")
            values.append(owner_id)
        for field in ("priority", "status", "category"):
            value = getattr(filters, field)
            if value:
                clauses.append(f"{field} = ?")
                values.append(value)
        if filters.search:
            clauses.append("(ticket_id LIKE ? OR title LIKE ? OR issue_description LIKE ?)")
            term = f"%{filters.search}%"
            values.extend((term, term, term))
        where = f" WHERE {' AND '.join(clauses)}" if clauses else ""
        sort = filters.sort if filters.sort in {"created_at", "updated_at", "priority", "status", "ticket_id"} else "created_at"
        order = "ASC" if filters.order.lower() == "asc" else "DESC"
        connection = connect(self.settings)
        try:
            total = connection.execute(f"SELECT COUNT(*) FROM tickets{where}", values).fetchone()[0]
            offset = (filters.page - 1) * filters.page_size
            rows = connection.execute(f"SELECT * FROM tickets{where} ORDER BY {sort} {order} LIMIT ? OFFSET ?", [*values, filters.page_size, offset]).fetchall()
            return {"items": [self._decode(row) for row in rows], "total": total, "page": filters.page, "page_size": filters.page_size}
        finally:
            connection.close()

    def stats(self, owner_id: int | None = None, admin: bool = False) -> dict[str, Any]:
        connection = connect(self.settings)
        try:
            owner_clause = " WHERE owner_user_id = ?" if owner_id is not None and not admin else ""
            values = (owner_id,) if owner_clause else ()
            total = connection.execute(f"SELECT COUNT(*) FROM tickets{owner_clause}", values).fetchone()[0]
            rows = connection.execute(f"SELECT status, COUNT(*) AS count FROM tickets{owner_clause} GROUP BY status", values).fetchall()
            critical_clause = (" AND owner_user_id = ?" if owner_clause else "")
            priority_values = (owner_id,) if critical_clause else ()
            priority_rows = connection.execute(f"SELECT COUNT(*) FROM tickets WHERE priority = 'Critical' AND status NOT IN ('Resolved', 'Closed'){critical_clause}", priority_values).fetchone()[0]
            result = {"total": total, "open": 0, "in_progress": 0, "pending": 0, "resolved": 0, "closed": 0, "critical_active": priority_rows}
            for row in rows:
                result[row["status"].lower().replace(" ", "_")] = row["count"]
            return result
        finally:
            connection.close()

    def get(self, ticket_id: str, owner_id: int | None = None, admin: bool = False) -> dict[str, Any] | None:
        connection = connect(self.settings)
        try:
            if owner_id is not None and not admin:
                row = connection.execute("SELECT * FROM tickets WHERE ticket_id = ? AND owner_user_id = ?", (ticket_id, owner_id)).fetchone()
            else:
                row = connection.execute("SELECT * FROM tickets WHERE ticket_id = ?", (ticket_id,)).fetchone()
            return self._decode(row) if row else None
        finally:
            connection.close()

    def history(self, ticket_id: str, owner_id: int | None = None, admin: bool = False) -> list[dict[str, Any]]:
        connection = connect(self.settings)
        try:
            query = "SELECT h.* FROM ticket_history h JOIN tickets t ON t.id = h.ticket_row_id WHERE t.ticket_id = ?"
            values: tuple[Any, ...] = (ticket_id,)
            if owner_id is not None and not admin:
                query += " AND t.owner_user_id = ?"
                values += (owner_id,)
            rows = connection.execute(query + " ORDER BY h.id ASC", values).fetchall()
            return [dict(row) for row in rows]
        finally:
            connection.close()

    def update_status(self, ticket_id: str, new_status: str, note: str | None = None, owner_id: int | None = None, admin: bool = False) -> dict[str, Any]:
        if new_status not in STATUSES:
            raise ValueError("Invalid ticket status.")
        connection = connect(self.settings)
        try:
            connection.execute("BEGIN IMMEDIATE")
            if owner_id is not None and not admin:
                row = connection.execute("SELECT * FROM tickets WHERE ticket_id = ? AND owner_user_id = ?", (ticket_id, owner_id)).fetchone()
            else:
                row = connection.execute("SELECT * FROM tickets WHERE ticket_id = ?", (ticket_id,)).fetchone()
            if not row:
                raise LookupError("Ticket not found.")
            old_status = row["status"]
            if new_status not in TRANSITIONS[old_status]:
                raise ValueError(f"Invalid status transition from {old_status} to {new_status}.")
            now = self._now()
            resolved_at = now if new_status == "Resolved" else row["resolved_at"]
            if new_status == "In Progress":
                resolved_at = None
            connection.execute("UPDATE tickets SET status = ?, updated_at = ?, resolved_at = ? WHERE ticket_id = ?", (new_status, now, resolved_at, ticket_id))
            connection.execute("INSERT INTO ticket_history (ticket_row_id, event_type, previous_status, new_status, event_description, created_at) VALUES (?, ?, ?, ?, ?, ?)", (row["id"], "status_changed", old_status, new_status, note or f"Status changed from {old_status} to {new_status}.", now))
            updated = connection.execute("SELECT * FROM tickets WHERE ticket_id = ?", (ticket_id,)).fetchone()
            connection.commit()
            audit_logger.info("ticket_status_changed ticket_id=%s new_status=%s", ticket_id, new_status)
            return self._decode(updated)
        except Exception:
            connection.rollback()
            raise
        finally:
            connection.close()
