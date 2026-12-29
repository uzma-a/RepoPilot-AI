import logging
import httpx
from fastapi import APIRouter, Response
from sqlalchemy import text
from app.core.config import get_settings
from app.db.session import get_engine
from app.schemas.health import Health

router = APIRouter()
log = logging.getLogger(__name__)


def check_database() -> bool:
    try:
        with get_engine().connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:
        log.exception("database check failed")
        return False


def check_qdrant() -> bool:
    try:
        return httpx.get(f"{get_settings().qdrant_url}/readyz", timeout=3).is_success
    except httpx.HTTPError:
        log.warning("qdrant check failed")
        return False


@router.get("/health", response_model=Health)
def health(response: Response) -> Health:
    checks = {"database": check_database(), "qdrant": check_qdrant()}
    ok = all(checks.values())
    response.status_code = 200 if ok else 503
    return Health(status="ok" if ok else "degraded", checks=checks)
