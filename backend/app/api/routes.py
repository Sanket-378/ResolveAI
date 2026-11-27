from fastapi import APIRouter

router = APIRouter(prefix="/api")


@router.get("/health")
def health_check() -> dict[str, str]:
    """Return a lightweight readiness response for local development."""
    return {"status": "ok", "service": "resolveai-backend"}

