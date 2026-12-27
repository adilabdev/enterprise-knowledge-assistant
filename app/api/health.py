"""/health: uygulama ayakta mi?  /health/ready: bagimliliklari hazir mi?"""
import logging

import httpx
import psycopg
from fastapi import APIRouter, Request, Response

from app.config import settings

router = APIRouter()    
logger = logging.getLogger(__name__)


def check_postgres() -> bool:
    try:
        with psycopg.connect(
            host=settings.postgres_host,
            port=settings.postgres_port,
            user=settings.postgres_user,
            password=settings.postgres_password,
            dbname=settings.postgres_db,
            connect_timeout=3,
        ) as conn:
            conn.execute("SELECT 1")
        return True
    except psycopg.Error:
        logger.exception("PostgreSQL erisilemiyor")
        return False


def check_qdrant() -> bool:
    try:
        return httpx.get(f"{settings.qdrant_url}/readyz", timeout=3).status_code == 200
    except httpx.HTTPError:
        logger.exception("Qdrant erisilemiyor")
        return False


@router.get("/health")
def health() -> dict:
    return {"status": "ok"}


@router.get("/health/ready")
def ready(request: Request, response: Response) -> dict:
    checks = {
        "postgres": check_postgres(),
        "qdrant": check_qdrant(),
        "models": getattr(request.app.state, "service", None) is not None,
    }
    if not all(checks.values()):
        response.status_code = 503   # "şu an hizmet veremiyorum"
    return checks