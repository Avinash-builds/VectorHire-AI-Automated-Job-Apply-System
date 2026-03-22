"""
Applications API Routes
Endpoints for tracking and managing job applications.
"""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Any

from database.connection import SessionLocal
from database.crud import (
    get_applications, update_application_status,
    get_application_stats, get_today_application_count,
)
from database.models import ApplicationStatus

router = APIRouter()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ─── Schemas ─────────────────────────────────────────

class ApplicationStatusUpdate(BaseModel):
    status: str  # pending, applied, viewed, interview, rejected, offer, accepted
    notes: str = ""


# ─── Endpoints ───────────────────────────────────────

@router.get("/")
async def list_applications(
    status: str | None = None,
    limit: int = Query(default=50, le=200),
    db: Session = Depends(get_db),
):
    """List all applications with optional status filter."""
    app_status = None
    if status:
        try:
            app_status = ApplicationStatus(status)
        except ValueError:
            raise HTTPException(400, f"Invalid status: {status}")

    apps = get_applications(db, status=app_status, limit=limit)
    return {
        "total": len(apps),
        "applications": [_app_to_dict(a) for a in apps],
    }


@router.get("/stats")
async def application_statistics(db: Session = Depends(get_db)):
    """Get application statistics and today's count."""
    stats = get_application_stats(db)
    return stats


@router.get("/today")
async def today_count(db: Session = Depends(get_db)):
    """Get today's application count (for daily limit tracking)."""
    from config.settings import settings

    count = get_today_application_count(db)
    limit = settings.auto_apply.daily_limit
    return {
        "today_count": count,
        "daily_limit": limit,
        "remaining": max(0, limit - count),
        "limit_reached": count >= limit,
    }


@router.patch("/{app_id}/status")
async def update_status(
    app_id: int,
    body: ApplicationStatusUpdate,
    db: Session = Depends(get_db),
):
    """Update application status (e.g., mark as interview/rejected)."""
    try:
        status = ApplicationStatus(body.status)
    except ValueError:
        raise HTTPException(400, f"Invalid status: {body.status}")

    result = update_application_status(db, app_id, status, notes=body.notes)
    if not result:
        raise HTTPException(404, "Application not found")

    return {"message": f"Application {app_id} updated to {body.status}"}


# ─── Helper ──────────────────────────────────────────

def _app_to_dict(app) -> dict[str, Any]:
    """Convert Application ORM to dict."""
    return {
        "id": app.id,
        "job_id": app.job_id,
        "resume_path": app.resume_path,
        "cover_letter_path": app.cover_letter_path,
        "match_score": app.match_score,
        "status": app.status.value if app.status else "pending",
        "applied_at": str(app.applied_at) if app.applied_at else None,
        "notes": app.notes,
        "follow_up_date": str(app.follow_up_date) if app.follow_up_date else None,
        "response_received": app.response_received,
        "created_at": str(app.created_at) if app.created_at else None,
    }
