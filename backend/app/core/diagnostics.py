"""Safe diagnostic logging helpers for local backend troubleshooting."""

from __future__ import annotations

import logging
import re
import traceback

logger = logging.getLogger("resolveai.diagnostics")

_SECRET_PATTERNS = (
    (re.compile(r"(?i)(authorization\s*[:=]\s*bearer\s+)[^\s]+"), r"\1[redacted]"),
    (re.compile(r"(?i)(api[_-]?key\s*[:=]\s*)[^\s,;]+"), r"\1[redacted]"),
    (re.compile(r"(?i)(cookie\s*[:=]\s*)[^\r\n]+"), r"\1[redacted]"),
    (re.compile(r"(?i)(password\s*[:=]\s*)[^\s,;]+"), r"\1[redacted]"),
)


def sanitize(value: object, limit: int = 1000) -> str:
    text = str(value)
    for pattern, replacement in _SECRET_PATTERNS:
        text = pattern.sub(replacement, text)
    return text[:limit]


def log_exception(message: str, exc: BaseException, **fields: object) -> None:
    context = " ".join(f"{key}={sanitize(value, 200)!r}" for key, value in fields.items())
    trace = sanitize(traceback.format_exc(), 4000)
    logger.error("%s %s exception_type=%s exception=%r traceback=%s", message, context, type(exc).__name__, sanitize(exc), trace)
