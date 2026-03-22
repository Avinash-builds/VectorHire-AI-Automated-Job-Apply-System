"""
Jobs API Routes
CRUD endpoints for scraped job listings.
"""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Any

from database.connection import SessionLocal
from database.crud import (
    get_all_jobs, get_job_by_id, get_pending_jobs,
    update_job_score, update_job_status, get_job_stats, save_job,
)
from database.models import JobStatus, Platform

router = APIRouter()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ─── Schemas ─────────────────────────────────────────

class JobCreate(BaseModel):
    title: str
    company: str
    url: str
    location: str = ""
    platform: str = "other"
    description: str = ""
    salary_range: str = ""
    experience_required: str = ""

class JobStatusUpdate(BaseModel):
    status: str  # new, matched, applied, ignored, expired

class AnalyzeRequest(BaseModel):
    job_id: int


# ─── Endpoints ───────────────────────────────────────

@router.get("/")
async def list_jobs(
    status: str | None = None,
    platform: str | None = None,
    min_score: float = 0.0,
    limit: int = Query(default=50, le=200),
    offset: int = Query(default=0, ge=0),
    db: Session = Depends(get_db),
):
    """List all jobs with optional filters."""
    job_status = None
    if status:
        try:
            job_status = JobStatus(status)
        except ValueError:
            raise HTTPException(400, f"Invalid status: {status}")

    job_platform = None
    if platform:
        try:
            job_platform = Platform(platform)
        except ValueError:
            raise HTTPException(400, f"Invalid platform: {platform}")

    jobs = get_all_jobs(
        db,
        status=job_status,
        platform=job_platform,
        min_score=min_score,
        limit=limit,
        offset=offset,
    )

    return {
        "total": len(jobs),
        "jobs": [_job_to_dict(j) for j in jobs],
    }


@router.get("/pending")
async def list_pending_jobs(
    min_score: float = Query(default=70.0),
    db: Session = Depends(get_db),
):
    """Get jobs ready for auto-apply (status=NEW/MATCHED, score >= threshold)."""
    jobs = get_pending_jobs(db, min_score=min_score)
    return {
        "total": len(jobs),
        "min_score": min_score,
        "jobs": [_job_to_dict(j) for j in jobs],
    }


@router.get("/stats")
async def job_statistics(db: Session = Depends(get_db)):
    """Get aggregate job statistics."""
    return get_job_stats(db)


@router.get("/{job_id}")
async def get_job(job_id: int, db: Session = Depends(get_db)):
    """Get a single job by ID."""
    job = get_job_by_id(db, job_id)
    if not job:
        raise HTTPException(404, "Job not found")
    return _job_to_dict(job)


@router.post("/")
async def create_job(job: JobCreate, db: Session = Depends(get_db)):
    """Manually add a job listing."""
    try:
        platform = Platform(job.platform)
    except ValueError:
        platform = Platform.OTHER

    result = save_job(db, {
        "title": job.title,
        "company": job.company,
        "url": job.url,
        "location": job.location,
        "platform": platform,
        "description": job.description,
        "salary_range": job.salary_range,
        "experience_required": job.experience_required,
    })

    if not result:
        raise HTTPException(409, "Job with this URL already exists")

    return {"message": "Job created", "job_id": result.id}


@router.patch("/{job_id}/status")
async def update_status(
    job_id: int,
    body: JobStatusUpdate,
    db: Session = Depends(get_db),
):
    """Update job status."""
    try:
        status = JobStatus(body.status)
    except ValueError:
        raise HTTPException(400, f"Invalid status: {body.status}")

    update_job_status(db, job_id, status)
    return {"message": f"Job {job_id} status updated to {body.status}"}


@router.post("/{job_id}/analyze")
async def analyze_job(job_id: int, db: Session = Depends(get_db)):
    """Analyze a job with AI engine (parse JD + match skills)."""
    job = get_job_by_id(db, job_id)
    if not job:
        raise HTTPException(404, "Job not found")

    if not job.description:
        raise HTTPException(400, "Job has no description to analyze")

    try:
        from ai_engine.jd_parser import parse_jd
        from ai_engine.skill_matcher import match_skills
        from config.profile_loader import load_profile

        # Parse JD
        parsed = parse_jd(job.description)

        # Match skills
        profile = load_profile()
        match_result = match_skills(profile.all_skills_flat, parsed.get("skills", []))

        # Update job
        update_job_score(
            db, job_id,
            score=match_result["score"],
            matched=match_result.get("matched_skills", []),
            missing=match_result.get("missing", []),
        )

        return {
            "job_id": job_id,
            "parsed_skills": parsed.get("skills", []),
            "match_score": match_result["score"],
            "matched_skills": match_result.get("matched_skills", []),
            "missing_skills": match_result.get("missing", []),
            "suggestions": match_result.get("suggestions", []),
            "domain": parsed.get("domain", "general"),
            "experience": parsed.get("experience", {}),
        }

    except Exception as e:
        raise HTTPException(500, f"Analysis failed: {str(e)}")


# ─── Helper ──────────────────────────────────────────

def _job_to_dict(job) -> dict[str, Any]:
    """Convert Job ORM object to dict."""
    return {
        "id": job.id,
        "title": job.title,
        "company": job.company,
        "location": job.location,
        "platform": job.platform.value if job.platform else "other",
        "url": job.url,
        "description": (job.description or "")[:500],
        "salary_range": job.salary_range,
        "experience_required": job.experience_required,
        "match_score": job.match_score,
        "matched_skills": job.matched_skills or [],
        "missing_skills": job.missing_skills or [],
        "status": job.status.value if job.status else "new",
        "scraped_at": str(job.scraped_at) if job.scraped_at else None,
    }
