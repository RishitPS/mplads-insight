"""FastAPI REST service exposing UP MPLADS audit analytics and live anomaly scoring."""

from __future__ import annotations

import os
from contextlib import asynccontextmanager
from typing import AsyncIterator

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware

from backend.schemas import (
    NetworkResponse,
    OverviewResponse,
    ScoreWorkRequest,
    ScoreWorkResponse,
    WorkDossierResponse,
    WorksPageResponse,
)
from backend.store import AuditDataStore


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Load scored Parquet datasets and trained model bundle on startup."""
    app.state.store = AuditDataStore()
    yield


app = FastAPI(
    title="MPLADS Insight Audit API",
    description="Anomaly detection, financial auditing, and entity-concentration API for UP MPLADS works.",
    version="1.0.0",
    lifespan=lifespan,
)

raw_origins = os.getenv("ALLOWED_ORIGINS", "*").strip()
if raw_origins == "*":
    allow_origins = ["*"]
    allow_credentials = False
else:
    allow_origins = [o.strip().rstrip("/") for o in raw_origins.split(",") if o.strip()]
    allow_credentials = True

app.add_middleware(
    CORSMiddleware,
    allow_origins=allow_origins,
    allow_credentials=allow_credentials,
    allow_methods=["*"],
    allow_headers=["*"],
)


def _get_store(request: Request) -> AuditDataStore:
    store: AuditDataStore | None = getattr(request.app.state, "store", None)
    if store is None:
        store = AuditDataStore()
        request.app.state.store = store
    return store


@app.get("/api/health")
def health_check(request: Request) -> dict[str, object]:
    """Readiness check reporting loaded dataset sizes."""
    store = _get_store(request)
    return {
        "status": "ok",
        "works_loaded": len(store.works_df),
        "transactions_loaded": len(store.exp_df),
    }


@app.get("/api/overview", response_model=OverviewResponse)
def get_overview(request: Request) -> OverviewResponse:
    """Return executive KPIs, risk tiers, top HHI IDAs, and threshold histograms."""
    return _get_store(request).get_overview()


@app.get("/api/works", response_model=WorksPageResponse)
def list_works(
    request: Request,
    risk_tier: str | None = Query(default=None),
    district: str | None = Query(default=None),
    ida: str | None = Query(default=None),
    constituency: str | None = Query(default=None),
    work_status: str | None = Query(default=None),
    min_score: float | None = Query(default=None, ge=0.0, le=100.0),
    max_score: float | None = Query(default=None, ge=0.0, le=100.0),
    search: str | None = Query(default=None),
    sort_by: str = Query(default="composite_risk_score"),
    sort_dir: str = Query(default="desc"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
) -> WorksPageResponse:
    """Return paginated, sortable, filterable list of scored MPLADS works."""
    return _get_store(request).query_works(
        risk_tier=risk_tier,
        district=district,
        ida=ida,
        constituency=constituency,
        work_status=work_status,
        min_score=min_score,
        max_score=max_score,
        search=search,
        sort_by=sort_by,
        sort_dir=sort_dir,
        page=page,
        page_size=page_size,
    )


@app.get("/api/works/{work_id:path}", response_model=WorkDossierResponse)
def get_work_dossier(request: Request, work_id: str) -> WorkDossierResponse:
    """Return full audit dossier, feature attributions, and expenditure transactions for a work."""
    dossier = _get_store(request).get_work_dossier(work_id)
    if dossier is None:
        raise HTTPException(status_code=404, detail=f"Work ID '{work_id}' not found.")
    return dossier


@app.get("/api/network", response_model=NetworkResponse)
def get_network(
    request: Request,
    constituency: str | None = Query(default=None),
    ida: str | None = Query(default=None),
    min_spend: float = Query(default=0.0, ge=0.0),
    min_hhi: float = Query(default=0.0, ge=0.0, le=10000.0),
    limit: int = Query(default=40, ge=1, le=200),
) -> NetworkResponse:
    """Return MP -> IDA -> Vendor entity graph, HHI summary, and vendor shares."""
    return _get_store(request).get_network(
        constituency=constituency,
        ida=ida,
        min_spend=min_spend,
        min_hhi=min_hhi,
        limit=limit,
    )


@app.post("/api/score", response_model=ScoreWorkResponse)
def score_work(request: Request, payload: ScoreWorkRequest) -> ScoreWorkResponse:
    """Score a custom/hypothetical work payload in real time using the trained anomaly bundle."""
    return _get_store(request).score_custom_work(payload)
