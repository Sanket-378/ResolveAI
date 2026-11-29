"""Environment-backed application configuration."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[3]
load_dotenv(PROJECT_ROOT / ".env")


@dataclass(frozen=True)
class Settings:
    google_api_key: str | None
    gemini_model: str
    gemini_timeout_ms: int
    frontend_origins: tuple[str, ...]
    embedding_model: str
    chunk_size: int
    chunk_overlap: int
    retrieval_k: int
    rag_max_distance: float
    semantic_candidates: int
    bm25_candidates: int
    rrf_k: int
    bm25_weight: float
    semantic_weight: float
    max_agent_iterations: int
    ticket_db_path: Path
    chroma_db_path: Path
    knowledge_base_path: Path


def _csv_values(value: str) -> tuple[str, ...]:
    return tuple(item.strip() for item in value.split(",") if item.strip())


def _timeout_ms(value: str) -> int:
    try:
        return max(1000, min(int(value), 120000))
    except ValueError:
        return 15000


def _positive_int(value: str, default: int, maximum: int) -> int:
    try:
        return max(1, min(int(value), maximum))
    except ValueError:
        return default


def _non_negative_float(value: str, default: float) -> float:
    try:
        return max(0.0, float(value))
    except ValueError:
        return default


def _resolve_path(value: str, default: Path) -> Path:
    path = Path(value)
    return path if path.is_absolute() else PROJECT_ROOT / path


def get_settings() -> Settings:
    return Settings(
        google_api_key=os.getenv("GOOGLE_API_KEY") or None,
        gemini_model=os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite"),
        gemini_timeout_ms=_timeout_ms(os.getenv("GEMINI_TIMEOUT_MS", "15000")),
        frontend_origins=_csv_values(os.getenv("FRONTEND_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")),
        embedding_model=os.getenv("EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2"),
        chunk_size=_positive_int(os.getenv("RAG_CHUNK_SIZE", "800"), 800, 4000),
        chunk_overlap=_positive_int(os.getenv("RAG_CHUNK_OVERLAP", "150"), 150, 1000),
        retrieval_k=_positive_int(os.getenv("RAG_RETRIEVAL_K", "5"), 5, 20),
        rag_max_distance=_non_negative_float(os.getenv("RAG_MAX_DISTANCE", "0.65"), 0.65),
        semantic_candidates=_positive_int(os.getenv("RAG_SEMANTIC_CANDIDATES", "15"), 15, 50),
        bm25_candidates=_positive_int(os.getenv("RAG_BM25_CANDIDATES", "15"), 15, 50),
        rrf_k=_positive_int(os.getenv("RAG_RRF_K", "60"), 60, 200),
        bm25_weight=_non_negative_float(os.getenv("RAG_BM25_WEIGHT", "1.0"), 1.0),
        semantic_weight=_non_negative_float(os.getenv("RAG_SEMANTIC_WEIGHT", "1.0"), 1.0),
        max_agent_iterations=_positive_int(os.getenv("AGENT_MAX_ITERATIONS", "3"), 3, 10),
        ticket_db_path=_resolve_path(os.getenv("TICKET_DB_PATH", "backend/data/resolveai.db"), PROJECT_ROOT / "backend/data/resolveai.db"),
        chroma_db_path=_resolve_path(os.getenv("CHROMA_DB_PATH", "backend/data/chroma_db"), PROJECT_ROOT / "backend/data/chroma_db"),
        knowledge_base_path=_resolve_path(os.getenv("KNOWLEDGE_BASE_PATH", "backend/knowledge_base"), PROJECT_ROOT / "backend/knowledge_base"),
    )

