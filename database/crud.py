"""
Database CRUD Operations
All database read/write functions in one place.
"""

from datetime import datetime, timezone, timedelta
from sqlalchemy.orm import Session
from sqlalchemy import func, and_
from loguru import logger

from database.models import (
    Job, Application, Resume, CoverLetter,
    InterviewQuestion, JobSearchLog, DailyStats,
    JobStatus, ApplicationStatus, Platform,
)


# ─── JOB Operations ──────────────────────────────────

def save_job(db: Session, job_data: dict) -> Job | None:
    """Save a new job. Skip if URL already exists (duplicate check)."""
    existing = db.query(Job).filter(Job.url == job_data.get("url")).first()
    if existing:
        logger.debug(f"⏭️ Duplicate job skipped: {job_data.get('title')}")
        return None

    job = Job(**job_data)
    db.add(job)
    db.commit()
    db.refresh(job)
    logger.info(f"✅ Job saved: {job.title} @ {job.company}")
    return job


def save_jobs_batch(db: Session, jobs_data: list[dict]) -> dict:
    """Save multiple jobs, skip duplicates. Returns stats."""
    saved, skipped = 0, 0
    for data in jobs_data:
        result = save_job(db, data)
        if result:
            saved += 1
        else:
            skipped += 1
    return {"saved": saved, "skipped": skipped, "total": len(jobs_data)}


def get_all_jobs(
    db: Session,
    status: JobStatus | None = None,
    platform: Platform | None = None,
    min_score: float = 0.0,
    limit: int = 100,
    offset: int = 0,
) -> list[Job]:
    """Get jobs with optional filters."""
    query = db.query(Job)

    if status:
        query = query.filter(Job.status == status)
    if platform:
        query = query.filter(Job.platform == platform)
    if min_score > 0:
        query = query.filter(Job.match_score >= min_score)

    return (
        query.order_by(Job.match_score.desc(), Job.scraped_at.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )


def get_job_by_id(db: Session, job_id: int) -> Job | None:
    """Get a single job by ID."""
    return db.query(Job).filter(Job.id == job_id).first()


def get_pending_jobs(db: Session, min_score: float = 70.0) -> list[Job]:
    """Get jobs ready for auto-apply (matched, not yet applied)."""
    return (
        db.query(Job)
        .filter(
            and_(
                Job.status.in_([JobStatus.NEW, JobStatus.MATCHED]),
                Job.match_score >= min_score,
            )
        )
        .order_by(Job.match_score.desc())
        .all()
    )


def update_job_score(
    db: Session, job_id: int, score: float,
    matched: list[str], missing: list[str]
) -> Job | None:
    """Update match score and skill match details."""
    job = get_job_by_id(db, job_id)
    if job:
        job.match_score = score
        job.matched_skills = matched
        job.missing_skills = missing
        job.status = JobStatus.MATCHED
        db.commit()
        db.refresh(job)
    return job


def update_job_status(db: Session, job_id: int, status: JobStatus):
    """Update job status."""
    job = get_job_by_id(db, job_id)
    if job:
        job.status = status
        db.commit()


def get_job_stats(db: Session) -> dict:
    """Get aggregate job statistics."""
    total = db.query(func.count(Job.id)).scalar()
    by_status = dict(
        db.query(Job.status, func.count(Job.id))
        .group_by(Job.status)
        .all()
    )
    avg_score = db.query(func.avg(Job.match_score)).scalar() or 0.0
    by_platform = dict(
        db.query(Job.platform, func.count(Job.id))
        .group_by(Job.platform)
        .all()
    )
    return {
        "total": total,
        "by_status": {k.value if k else "none": v for k, v in by_status.items()},
        "avg_match_score": round(avg_score, 1),
        "by_platform": {k.value if k else "none": v for k, v in by_platform.items()},
    }


# ─── APPLICATION Operations ──────────────────────────

def save_application(db: Session, app_data: dict) -> Application:
    """Create a new application record."""
    application = Application(**app_data)
    db.add(application)
    db.commit()
    db.refresh(application)
    logger.info(f"✅ Application created for job_id={application.job_id}")
    return application


def update_application_status(
    db: Session, app_id: int, status: ApplicationStatus, notes: str = ""
) -> Application | None:
    """Update application status."""
    app = db.query(Application).filter(Application.id == app_id).first()
    if app:
        app.status = status
        if notes:
            app.notes = notes
        if status == ApplicationStatus.APPLIED:
            app.applied_at = datetime.now(timezone.utc)
        db.commit()
        db.refresh(app)
    return app


def get_applications(
    db: Session,
    status: ApplicationStatus | None = None,
    limit: int = 100,
) -> list[Application]:
    """Get applications with optional status filter."""
    query = db.query(Application)
    if status:
        query = query.filter(Application.status == status)
    return query.order_by(Application.created_at.desc()).limit(limit).all()


def get_today_application_count(db: Session) -> int:
    """Count today's applications (for daily limit check)."""
    today_start = datetime.now(timezone.utc).replace(
        hour=0, minute=0, second=0, microsecond=0
    )
    return (
        db.query(func.count(Application.id))
        .filter(
            and_(
                Application.applied_at >= today_start,
                Application.status == ApplicationStatus.APPLIED,
            )
        )
        .scalar()
        or 0
    )


def get_application_stats(db: Session) -> dict:
    """Get application statistics."""
    total = db.query(func.count(Application.id)).scalar()
    by_status = dict(
        db.query(Application.status, func.count(Application.id))
        .group_by(Application.status)
        .all()
    )
    today_count = get_today_application_count(db)
    return {
        "total": total,
        "today": today_count,
        "by_status": {k.value if k else "none": v for k, v in by_status.items()},
    }


# ─── RESUME Operations ───────────────────────────────

def save_resume(db: Session, resume_data: dict) -> Resume:
    """Save a generated resume."""
    # Deactivate old versions for same job
    db.query(Resume).filter(
        Resume.job_id == resume_data.get("job_id")
    ).update({"is_active": False})

    resume = Resume(**resume_data)
    db.add(resume)
    db.commit()
    db.refresh(resume)
    logger.info(f"✅ Resume saved: job_id={resume.job_id}, ATS={resume.ats_score}")
    return resume


def get_resume_by_job(db: Session, job_id: int) -> Resume | None:
    """Get the latest active resume for a job."""
    return (
        db.query(Resume)
        .filter(and_(Resume.job_id == job_id, Resume.is_active == True))
        .order_by(Resume.generated_at.desc())
        .first()
    )


# ─── SEARCH LOG Operations ───────────────────────────

def save_search_log(db: Session, log_data: dict) -> JobSearchLog:
    """Log a scraper run."""
    log = JobSearchLog(**log_data)
    db.add(log)
    db.commit()
    db.refresh(log)
    return log


# ─── DAILY STATS Operations ──────────────────────────

def save_daily_stats(db: Session, stats_data: dict) -> DailyStats:
    """Save or update daily statistics."""
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    existing = db.query(DailyStats).filter(DailyStats.date == today).first()

    if existing:
        for key, value in stats_data.items():
            setattr(existing, key, value)
        db.commit()
        db.refresh(existing)
        return existing
    else:
        stats = DailyStats(date=today, **stats_data)
        db.add(stats)
        db.commit()
        db.refresh(stats)
        return stats


def get_daily_stats(db: Session, date: str | None = None) -> DailyStats | None:
    """Get daily stats for a given date (default: today)."""
    if date is None:
        date = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    return db.query(DailyStats).filter(DailyStats.date == date).first()

