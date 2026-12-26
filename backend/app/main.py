from __future__ import annotations

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import approvals, assistant, audit, dashboard, disputes, evidence, fraud_intelligence, system
from app.config import get_settings
from app.repositories.json_store import JsonStore
from app.services.investigator import ensure_initial_investigations


@asynccontextmanager
async def lifespan(_: FastAPI):
    store = JsonStore()
    ensure_initial_investigations(store)
    yield


settings = get_settings()

app = FastAPI(
    title=f"{settings.app_name} API",
    description=f"{settings.app_tagline} — Local Dispute Investigation & Fraud Detection Platform",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/", tags=["system"])
@app.get("/health", tags=["system"])
def root_health_check() -> dict[str, str]:
    return {
        "status": "ok",
        "service": settings.app_name,
        "tagline": settings.app_tagline,
        "env": settings.app_env,
        "ai_provider": settings.ai_provider,
    }


app.include_router(system.router)
app.include_router(dashboard.router)
app.include_router(disputes.router)
app.include_router(assistant.router)
app.include_router(evidence.router)
app.include_router(approvals.router)
app.include_router(audit.router)
app.include_router(fraud_intelligence.router)
