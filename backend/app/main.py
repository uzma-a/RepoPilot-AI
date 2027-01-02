import logging
from fastapi import FastAPI
from app.api.health import router
from app.api.repositories import router as repositories
from app.core.config import get_settings

logging.basicConfig(level=get_settings().log_level,
                    format="%(asctime)s %(levelname)s %(name)s %(message)s")
from app.api.search import router as search

from app.api.chat import router as chat

from app.api.graph import router as graph

from app.api.impact import router as impact

from app.api.evaluations import router as evaluations

app = FastAPI(title="RepoPilot AI")
app.include_router(router, prefix="/api/v1")
app.include_router(repositories, prefix="/api/v1")
app.include_router(search, prefix="/api/v1")
app.include_router(chat, prefix="/api/v1")
app.include_router(graph, prefix="/api/v1")
app.include_router(impact, prefix="/api/v1")
app.include_router(evaluations, prefix="/api/v1")
