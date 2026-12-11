"""GU ThesisTrack API — FastAPI entrypoint (API v1).

Run:  uvicorn app.main:app --reload   (from backend/)
Docs: /docs (Swagger) and /redoc — see docs/openapi.yaml for the summary.
"""
from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .routers import (
    admin, analytics, audit, auth, basr, cases, compliance, examiners,
    integrity, notifications, viva, workflows,
)

app = FastAPI(
    title="GU ThesisTrack API",
    description="Research Lifecycle & Thesis Governance SaaS — multi-tenant, RBAC, audited. "
                "Demo data is fictional and DEMO-labelled; Turnitin/WhatsApp/email are "
                "adapter stubs in DEMO mode unless configured.",
    version="0.1.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],  # tighten in production
    allow_credentials=True, allow_methods=["*"], allow_headers=["*"],
)

for router in (auth.router, cases.router, workflows.router, basr.router,
               compliance.router, integrity.router, examiners.router,
               viva.router, notifications.router, analytics.router,
               admin.router, audit.router):
    app.include_router(router, prefix="/api/v1")


@app.get("/health", tags=["health"])
def health():
    return {"status": "ok", "service": "gu-thesistrack", "version": "0.1.0"}


@app.get("/", tags=["health"])
def root():
    return {"service": "GU ThesisTrack API", "docs": "/docs", "health": "/health"}
