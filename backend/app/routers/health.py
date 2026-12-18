"""Liveness, readiness and metrics live at the root, outside the API prefix."""
from __future__ import annotations

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse, PlainTextResponse
from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.core.metrics import render_metrics
from app.database import get_db
from app.models.platform import OutboxEvent, WorkItem

router = APIRouter(tags=["health"])


@router.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@router.get("/health/ready")
def ready(db: Session = Depends(get_db)) -> JSONResponse:
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        return JSONResponse(status_code=503, content={"status": "unavailable", "database": "down"})
    return JSONResponse(content={"status": "ready", "database": "up"})


@router.get("/metrics", response_class=PlainTextResponse)
def metrics(db: Session = Depends(get_db)) -> str:
    extra: dict[str, float] = {}
    try:
        extra["outbox_ready_total"] = float(
            db.scalar(select(func.count()).select_from(OutboxEvent).where(OutboxEvent.status == "ready")) or 0
        )
        extra["work_item_ready_total"] = float(
            db.scalar(select(func.count()).select_from(WorkItem).where(WorkItem.status == "ready")) or 0
        )
    except Exception:
        pass
    return render_metrics(extra)
