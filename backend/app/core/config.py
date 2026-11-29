"""Environment-backed application configuration."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[3]
# Keep platform-provided environment variables (for example Render secrets)
# ahead of optional local .env values.
load_dotenv(PROJECT_ROOT / ".env", override=False)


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
    app_env: str = "development"
    jwt_secret_key: str = "resolveai-development-secret-change-me"
    jwt_access_token_expire_minutes: int = 60
    demo_enabled: bool = True
    demo_session_expire_minutes: int = 60
    cookie_secure: bool = False
    cookie_samesite: str = "lax"
    access_cookie_name: str = "resolveai_access"
    csrf_cookie_name: str = "resolveai_csrf"
    registration_rate_limit: int = 3
    registration_rate_window_seconds: int = 3600
    login_rate_limit: int = 5
    login_rate_window_seconds: int = 60
    demo_rate_limit: int = 3
    demo_rate_window_seconds: int = 3600
    employee_ai_per_minute: int = 10
    employee_ai_per_day: int = 30
    demo_ai_per_minute: int = 3
    demo_ai_per_day: int = 10
    global_gemini_daily_budget: int = 100
    gemini_concurrency_limit: int = 2
    max_request_bytes: int = 20000
    gemini_retry_attempts: int = 2
    gemini_retry_base_ms: int = 250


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


def _bool_value(value: str, default: bool) -> bool:
    normalized = value.strip().lower()
    if normalized in {"1", "true", "yes", "on"}:
        return True
    if normalized in {"0", "false", "no", "off"}:
        return False
    return default


def _validate_security(app_env: str, secret: str) -> None:
    if app_env == "production" and (len(secret) < 32 or secret == "resolveai-development-secret-change-me"):
        raise ValueError("JWT_SECRET_KEY must be a strong 32-character secret in production.")


def get_settings() -> Settings:
    app_env = os.getenv("APP_ENV", "development").strip().lower()
    secret = os.getenv("JWT_SECRET_KEY", "resolveai-development-secret-change-me")
    _validate_security(app_env, secret)
    cookie_secure = _bool_value(os.getenv("COOKIE_SECURE", "1" if app_env == "production" else "0"), app_env == "production")
    cookie_samesite = os.getenv("COOKIE_SAMESITE", "none" if cookie_secure else "lax").lower()
    if cookie_samesite not in {"lax", "strict", "none"}:
        cookie_samesite = "lax"
    return Settings(
        google_api_key=os.getenv("GOOGLE_API_KEY") or None,
        gemini_model=os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite"),
        gemini_timeout_ms=_timeout_ms(os.getenv("GEMINI_TIMEOUT_MS", "15000")),
        frontend_origins=_csv_values(os.getenv("CORS_ALLOWED_ORIGINS", os.getenv("FRONTEND_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173"))),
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
        app_env=app_env,
        jwt_secret_key=secret,
        jwt_access_token_expire_minutes=_positive_int(os.getenv("JWT_ACCESS_TOKEN_EXPIRE_MINUTES", "60"), 60, 1440),
        demo_enabled=_bool_value(os.getenv("DEMO_ENABLED", "true"), True),
        demo_session_expire_minutes=_positive_int(os.getenv("DEMO_SESSION_EXPIRE_MINUTES", "60"), 60, 1440),
        cookie_secure=cookie_secure,
        cookie_samesite=cookie_samesite,
        access_cookie_name=os.getenv("ACCESS_COOKIE_NAME", "resolveai_access"),
        csrf_cookie_name=os.getenv("CSRF_COOKIE_NAME", "resolveai_csrf"),
        registration_rate_limit=_positive_int(os.getenv("REGISTRATION_RATE_LIMIT", "3"), 3, 100),
        registration_rate_window_seconds=_positive_int(os.getenv("REGISTRATION_RATE_WINDOW_SECONDS", "3600"), 3600, 86400),
        login_rate_limit=_positive_int(os.getenv("LOGIN_RATE_LIMIT", "5"), 5, 100),
        login_rate_window_seconds=_positive_int(os.getenv("LOGIN_RATE_WINDOW_SECONDS", "60"), 60, 3600),
        demo_rate_limit=_positive_int(os.getenv("DEMO_RATE_LIMIT", "3"), 3, 100),
        demo_rate_window_seconds=_positive_int(os.getenv("DEMO_RATE_WINDOW_SECONDS", "3600"), 3600, 86400),
        employee_ai_per_minute=_positive_int(os.getenv("EMPLOYEE_AI_PER_MINUTE", "10"), 10, 1000),
        employee_ai_per_day=_positive_int(os.getenv("EMPLOYEE_AI_PER_DAY", "30"), 30, 10000),
        demo_ai_per_minute=_positive_int(os.getenv("DEMO_AI_PER_MINUTE", "3"), 3, 1000),
        demo_ai_per_day=_positive_int(os.getenv("DEMO_AI_PER_DAY", "10"), 10, 10000),
        global_gemini_daily_budget=_positive_int(os.getenv("GLOBAL_GEMINI_DAILY_BUDGET", "100"), 100, 100000),
        gemini_concurrency_limit=_positive_int(os.getenv("GEMINI_CONCURRENCY_LIMIT", "2"), 2, 100),
        max_request_bytes=_positive_int(os.getenv("MAX_REQUEST_BYTES", "20000"), 20000, 1000000),
        gemini_retry_attempts=_positive_int(os.getenv("GEMINI_RETRY_ATTEMPTS", "2"), 2, 3),
        gemini_retry_base_ms=_positive_int(os.getenv("GEMINI_RETRY_BASE_MS", "250"), 250, 5000),
    )

