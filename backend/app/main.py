from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import router
from app.core.config import get_settings
from app.services.database import initialize_database

settings = get_settings()
initialize_database(settings)

fastapi_app = FastAPI(
    title="ResolveAI API",
    description="Backend foundation for the ResolveAI IT support system.",
    version="0.1.0",
)

fastapi_app.include_router(router)

# Wrap the complete application so CORS headers are also present on errors
# raised outside FastAPI's normal handled-exception path.
app = CORSMiddleware(
    fastapi_app,
    allow_origins=list(settings.frontend_origins),
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "OPTIONS"],
    allow_headers=["Accept", "Content-Type"],
)

