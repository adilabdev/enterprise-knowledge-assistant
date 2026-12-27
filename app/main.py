import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.ask import router as ask_router
from app.api.health import router as health_router
from app.config import settings
from app.service import build_service
from app.api.auth import router as auth_router

logging.basicConfig(
    level=settings.log_level,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)


@asynccontextmanager
async def lifespan(app):
    logging.getLogger(__name__).info("modeller yükleniyor...")
    app.state.service = build_service()
    logging.getLogger(__name__).info("hazır")
    yield


app = FastAPI(title="Enterprise Knowledge Assistant", lifespan=lifespan)
app.include_router(health_router)
app.include_router(ask_router)
app.include_router(auth_router)