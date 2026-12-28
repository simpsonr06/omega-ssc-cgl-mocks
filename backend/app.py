"""OMEGA SRI V3 FastAPI Application Entrypoint."""
from __future__ import annotations

import sys
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

ENGINE_ROOT = Path(__file__).resolve().parent.parent
if str(ENGINE_ROOT) not in sys.path:
    sys.path.insert(0, str(ENGINE_ROOT))

from backend.admin.router import router as admin_router
from backend.cbt.router import router as cbt_router
from backend.core.auth_router import router as auth_router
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
    finally:
        db.close()


@asynccontextmanager
async def lifespan(_: FastAPI):
    bootstrap_v3()
    yield


app = FastAPI(title="OMEGA SRI V3 — Adaptive SSC CGL Platform", version="3.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(exams_router)
app.include_router(cbt_router)
app.include_router(study_router)
app.include_router(practice_router)
app.include_router(portal_router)
app.include_router(admin_router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "service": "omega-sri-v3"}

