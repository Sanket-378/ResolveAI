import logging
from time import perf_counter
from uuid import uuid4

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.routes import router
from app.core.config import get_settings
from app.services.database import initialize_database
from app.services.knowledge_base_service import ensure_knowledge_base

settings = get_settings()
initialize_database(settings)
logger = logging.getLogger("resolveai.diagnostics")
if settings.app_env != "production":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    logger.setLevel(logging.INFO)

fastapi_app = FastAPI(
    title="ResolveAI API",
    description="Backend foundation for the ResolveAI IT support system.",
    version="0.1.0",
    docs_url=None if settings.app_env == "production" else "/docs",
    redoc_url=None if settings.app_env == "production" else "/redoc",
)


@fastapi_app.on_event("startup")
def initialize_knowledge_base() -> None:
    ensure_knowledge_base(settings)


@fastapi_app.middleware("http")
async def request_size_guard(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID") or uuid4().hex
    started = perf_counter()
    logger.info("request_start request_id=%s method=%s route=%s", request_id, request.method, request.url.path)
    content_length = request.headers.get("content-length")
    if content_length and content_length.isdigit() and int(content_length) > settings.max_request_bytes:
        response = JSONResponse(status_code=413, content={"detail": "Request is too large."})
    else:
        response = await call_next(request)
    response.headers["X-Request-ID"] = request_id
    logger.info("request_complete request_id=%s method=%s route=%s status=%s duration_ms=%.1f", request_id, request.method, request.url.path, response.status_code, (perf_counter() - started) * 1000)
    return response

fastapi_app.include_router(router)

# Wrap the complete application so CORS headers are also present on errors
# raised outside FastAPI's normal handled-exception path.
app = CORSMiddleware(
    fastapi_app,
    allow_origins=list(settings.frontend_origins),
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
    allow_headers=["Accept", "Authorization", "Content-Type", "X-CSRF-Token"],
)

