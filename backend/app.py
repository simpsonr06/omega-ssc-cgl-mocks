"""OMEGA SRI V3 FastAPI Application Entrypoint."""
from __future__ import annotations

import os
import sys
import time
from collections import defaultdict
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

ENGINE_ROOT = Path(__file__).resolve().parent.parent
if str(ENGINE_ROOT) not in sys.path:
    sys.path.insert(0, str(ENGINE_ROOT))

from backend.admin.router import router as admin_router
from backend.analytics.engine import sync_learning_resources, sync_topic_taxonomy
from backend.analytics.router import router as analytics_router
from backend.cbt.router import router as cbt_router
from backend.core.auth_router import router as auth_router
from backend.core.config import settings
from backend.core.database import SessionLocal, init_db
from backend.exams.loader import ensure_default_tenant, seed_existing_omega_papers, sync_exam_configs
from backend.exams.router import router as exams_router
from backend.portal.router import router as portal_router
from backend.practice.router import router as practice_router
from backend.study.router import router as study_router


def bootstrap_v3() -> None:
    init_db()
    db = SessionLocal()
    try:
        ensure_default_tenant(db)
        sync_exam_configs(db)
        seed_existing_omega_papers(db)
        sync_topic_taxonomy(db)
        sync_learning_resources(db)
    finally:
        db.close()


@asynccontextmanager
async def lifespan(_: FastAPI):
    bootstrap_v3()
    yield


app = FastAPI(title="OMEGA SRI V3 — Adaptive SSC CGL Platform", version="3.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)

_AUTH_RATE_BUCKETS: dict[str, list[float]] = defaultdict(list)
_REDIS_RL_CLIENT = None


def _check_redis_rate_limit(ip: str, limit: int) -> bool | None:
    """Return True if allowed, False if rate-limited, or None if Redis is unavailable."""
    global _REDIS_RL_CLIENT
    redis_url = os.environ.get("OMEGA_REDIS_URL")
    if not redis_url or os.environ.get("OMEGA_CELERY_EAGER", "0") == "1":
        return None
    try:
        import redis

        if _REDIS_RL_CLIENT is None:
            _REDIS_RL_CLIENT = redis.Redis.from_url(redis_url, socket_connect_timeout=0.5, socket_timeout=0.5)
        window = int(time.time() // 60)
        key = f"omega:auth_rl:{ip}:{window}"
        cnt = _REDIS_RL_CLIENT.incr(key)
        if cnt == 1:
            _REDIS_RL_CLIENT.expire(key, 65)
        return cnt <= limit
    except Exception:
        return None


@app.middleware("http")
async def auth_rate_limit_middleware(request: Request, call_next):
    if request.url.path.startswith("/api/v1/auth/") and os.environ.get("OMEGA_RATE_LIMIT_ENABLED", "1") == "1":
        ip = request.client.host if request.client else "unknown"
        limit = int(os.environ.get("OMEGA_AUTH_RATE_LIMIT_PER_MIN", "60"))
        redis_ok = _check_redis_rate_limit(ip, limit)
        if redis_ok is False:
            return JSONResponse(status_code=429, content={"detail": "Too many authentication requests; retry shortly."})
        if redis_ok is None:
            now = time.time()
            bucket = [t for t in _AUTH_RATE_BUCKETS[ip] if now - t < 60.0]
            if len(bucket) >= limit:
                return JSONResponse(status_code=429, content={"detail": "Too many authentication requests; retry shortly."})
            bucket.append(now)
            _AUTH_RATE_BUCKETS[ip] = bucket
    return await call_next(request)

app.include_router(auth_router)
app.include_router(exams_router)
app.include_router(cbt_router)
app.include_router(analytics_router)
app.include_router(study_router)
app.include_router(practice_router)
app.include_router(portal_router)
app.include_router(admin_router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "omega-sri-v3"}

