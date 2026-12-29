import logging
from fastapi import FastAPI
from app.api.health import router
from app.api.repositories import router as repositories
from app.core.config import get_settings

logging.basicConfig(level=get_settings().log_level,
                    format="%(asctime)s %(levelname)s %(name)s %(message)s")
app = FastAPI(title="RepoPilot AI")
app.include_router(router, prefix="/api/v1")
app.include_router(repositories, prefix="/api/v1")
