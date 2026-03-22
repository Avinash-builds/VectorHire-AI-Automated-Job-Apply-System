"""
Statistics API Routes
Dashboard statistics and analytics endpoints.
"""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from database.connection import SessionLocal
from database.crud import (
    get_job_stats, get_application_stats,
    get_today_application_count, get_daily_stats,
)
from config.settings import settings

router = APIRouter()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


@router.get("/dashboard")
async def dashboard_stats(db: Session = Depends(get_db)):
    """
    Get all dashboard statistics in one call.
    Used by the frontend dashboard for the main view.
    """
    job_stats = get_job_stats(db)
    app_stats = get_application_stats(db)
    today_apps = get_today_application_count(db)

    return {
        "jobs": job_stats,
        "applications": app_stats,
        "today": {
            "applications_sent": today_apps,
            "daily_limit": settings.auto_apply.daily_limit,
            "remaining": max(0, settings.auto_apply.daily_limit - today_apps),
        },
        "config": {
            "min_match_score": settings.auto_apply.min_match_score,
            "dry_run": settings.auto_apply.dry_run,
            "platforms": ["naukri", "linkedin", "indeed"],
        },
    }


@router.get("/profile")
async def profile_summary():
    """Get user profile summary for dashboard."""
    try:
        from config.profile_loader import load_profile

        profile = load_profile()

        # Calculate completeness
        fields = [profile.name, profile.email, profile.phone]
        filled = sum(1 for f in fields if f)
        skills_filled = 1 if profile.all_skills_flat else 0
        projects_filled = 1 if profile.projects else 0
        completeness = int(((filled + skills_filled + projects_filled) / 5) * 100)

        return {
            "name": profile.name,
            "email": profile.email,
            "skills_count": len(profile.all_skills_flat),
            "top_skills": profile.all_skills_flat[:15],
            "projects_count": len(profile.projects),
            "target_roles": profile.target_roles,
            "completeness": completeness,
        }
    except Exception as e:
        return {"error": str(e)}


@router.get("/ai-status")
async def ai_engine_status():
    """Get AI engine component status."""
    status = {}

    # JD Parser
    try:
        from ai_engine.jd_parser import get_parser
        parser = get_parser()
        status["jd_parser"] = {
            "status": "ok",
            "spacy": parser.nlp is not None,
            "keybert": parser.kw_model is not None,
        }
    except Exception as e:
        status["jd_parser"] = {"status": "error", "error": str(e)}

    # Embeddings
    try:
        from ai_engine.embeddings import get_engine
        engine = get_engine()
        status["embeddings"] = {
            "status": "ok",
            "model": "all-MiniLM-L6-v2",
            "total_vectors": engine.total_vectors,
        }
    except Exception as e:
        status["embeddings"] = {"status": "error", "error": str(e)}

    # Skill Matcher
    try:
        from ai_engine.skill_matcher import match_skills
        test = match_skills(["python"], ["python"])
        status["skill_matcher"] = {
            "status": "ok",
            "test_score": test["score"],
        }
    except Exception as e:
        status["skill_matcher"] = {"status": "error", "error": str(e)}

    # ATS Optimizer
    try:
        from ai_engine.ats_optimizer import score_resume
        status["ats_optimizer"] = {"status": "ok"}
    except Exception as e:
        status["ats_optimizer"] = {"status": "error", "error": str(e)}

    return {
        "components": status,
        "overall": "ok" if all(
            c.get("status") == "ok" for c in status.values()
        ) else "degraded",
    }
