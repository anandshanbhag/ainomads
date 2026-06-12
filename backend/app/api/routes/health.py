from fastapi import APIRouter

from app.config import settings
from app.db.session import check_database
from app.services.tracing import tracing_status

router = APIRouter(tags=["health"])


@router.get("/health")
def health():
    return {
        "status": "ok",
        "service": settings.app_name,
        "environment": settings.app_env,
    }


@router.get("/health/ready")
def readiness():
    db_ok, db_message = check_database()
    status = "ok" if db_ok else "degraded"
    return {
        "status": status,
        "checks": {
            "database": {"ok": db_ok, "message": db_message},
            "langsmith_tracing": tracing_status(),
        },
    }
