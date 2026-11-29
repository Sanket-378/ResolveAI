"""Small SQLite infrastructure layer for the local ResolveAI demo."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from app.core.config import Settings, get_settings


SCHEMA = """
CREATE TABLE IF NOT EXISTS tickets (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ticket_id TEXT NOT NULL UNIQUE,
    proposal_id TEXT NOT NULL UNIQUE,
    conversation_id TEXT NOT NULL,
    title TEXT NOT NULL,
    issue_description TEXT NOT NULL,
    category TEXT NOT NULL,
    priority TEXT NOT NULL CHECK (priority IN ('Critical', 'High', 'Medium', 'Low')),
    business_impact TEXT NOT NULL,
    target_response_time TEXT,
    escalation_required INTEGER NOT NULL DEFAULT 0 CHECK (escalation_required IN (0, 1)),
    support_team TEXT,
    troubleshooting_steps TEXT NOT NULL DEFAULT '[]',
    supporting_citations TEXT NOT NULL DEFAULT '[]',
    status TEXT NOT NULL DEFAULT 'Open' CHECK (status IN ('Open', 'In Progress', 'Pending', 'Resolved', 'Closed')),
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    resolved_at TEXT
);

CREATE TABLE IF NOT EXISTS ticket_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ticket_row_id INTEGER NOT NULL,
    event_type TEXT NOT NULL,
    previous_status TEXT,
    new_status TEXT,
    event_description TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (ticket_row_id) REFERENCES tickets(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_tickets_status ON tickets(status);
CREATE INDEX IF NOT EXISTS idx_tickets_priority ON tickets(priority);
CREATE INDEX IF NOT EXISTS idx_tickets_category ON tickets(category);
CREATE INDEX IF NOT EXISTS idx_tickets_created_at ON tickets(created_at);
CREATE INDEX IF NOT EXISTS idx_ticket_history_ticket ON ticket_history(ticket_row_id);
"""


def connect(settings: Settings | None = None) -> sqlite3.Connection:
    selected = settings or get_settings()
    path = Path(selected.ticket_db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path, timeout=15, isolation_level=None)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    connection.execute("PRAGMA busy_timeout = 15000")
    return connection


def initialize_database(settings: Settings | None = None) -> None:
    connection = connect(settings)
    try:
        connection.executescript(SCHEMA)
    finally:
        connection.close()
