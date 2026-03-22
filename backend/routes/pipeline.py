"""
Pipeline API Routes
Endpoints to trigger scraping, analysis, and auto-apply pipelines.
"""

import asyncio
from fastapi import APIRouter, HTTPException, BackgroundTasks
from pydantic import BaseModel
from loguru import logger

router = APIRouter()


# ─── Schemas ─────────────────────────────────────────

class ScrapeRequest(BaseModel):
    keyword: str
    location: str = ""
    platforms: list[str] = ["naukri", "indeed"]
    max_pages: int = 3
    fetch_details: bool = False

class ApplyRequest(BaseModel):
    resume_path: str = ""
    platform: str = "naukri"
    max_applies: int = 5
    min_match_score: float = 70.0
    dry_run: bool = True
    generate_resume: bool = False

class ResumeRequest(BaseModel):
    job_id: int | None = None
    jd_skills: list[str] = []
    jd_keywords: list[str] = []
    job_title: str = ""
    company: str = ""
    use_llm: bool = False

class AnalyzeRequest(BaseModel):
    text: str
    match_with_profile: bool = True


# ─── Pipeline State (simple in-memory) ──────────────

_pipeline_status = {
    "scrape": {"running": False, "last_result": None},
    "apply": {"running": False, "last_result": None},
}


# ─── Scrape Pipeline ────────────────────────────────

@router.post("/scrape")
async def trigger_scrape(
    req: ScrapeRequest,
    background_tasks: BackgroundTasks,
):
    """
    Trigger job scraping pipeline.
    Runs in background — check /pipeline/scrape/status for results.
    """
    if _pipeline_status["scrape"]["running"]:
        raise HTTPException(409, "Scrape pipeline is already running")

    _pipeline_status["scrape"]["running"] = True
    _pipeline_status["scrape"]["last_result"] = {"status": "running"}

    background_tasks.add_task(
        _run_scrape,
        req.keyword,
        req.location,
        req.platforms,
        req.max_pages,
        req.fetch_details,
    )

    return {
        "message": "Scrape pipeline started",
        "keyword": req.keyword,
        "platforms": req.platforms,
        "check_status": "/api/pipeline/scrape/status",
    }


def _run_scrape(keyword, location, platforms, max_pages, fetch_details):
    """Background scrape task."""
    try:
        from automation.scraper_manager import ScraperManager

        manager = ScraperManager()
        result = manager.scrape_all(
            keyword=keyword,
            location=location,
            platforms=platforms,
            max_pages=max_pages,
            headless=True,
            fetch_details=fetch_details,
        )

        _pipeline_status["scrape"]["last_result"] = {
            "status": "completed",
            "total_jobs": len(result.get("jobs", [])),
            "stats": result.get("stats", {}),
            "duration": result.get("duration", 0),
        }
    except Exception as e:
        logger.error(f"Scrape pipeline failed: {e}")
        _pipeline_status["scrape"]["last_result"] = {
            "status": "failed",
            "error": str(e),
        }
    finally:
        _pipeline_status["scrape"]["running"] = False


@router.get("/scrape/status")
async def scrape_status():
    """Get scrape pipeline status."""
    return _pipeline_status["scrape"]


# ─── Auto-Apply Pipeline ────────────────────────────

@router.post("/apply")
async def trigger_apply(
    req: ApplyRequest,
    background_tasks: BackgroundTasks,
):
    """
    Trigger auto-apply pipeline.
    Uses pending jobs from database sorted by match score.
    """
    if _pipeline_status["apply"]["running"]:
        raise HTTPException(409, "Apply pipeline is already running")

    _pipeline_status["apply"]["running"] = True
    _pipeline_status["apply"]["last_result"] = {"status": "running"}

    background_tasks.add_task(
        _run_apply,
        req.resume_path,
        req.platform,
        req.max_applies,
        req.min_match_score,
        req.dry_run,
        req.generate_resume,
    )

    return {
        "message": "Apply pipeline started" + (" (DRY RUN)" if req.dry_run else ""),
        "max_applies": req.max_applies,
        "dry_run": req.dry_run,
        "check_status": "/api/pipeline/apply/status",
    }


def _run_apply(resume_path, platform, max_applies, min_match_score, dry_run, generate_resume):
    """Background apply task."""
    try:
        from automation.apply_manager import ApplyManager
        from database.connection import SessionLocal
        from database.crud import get_pending_jobs

        # Get pending jobs from database
        session = SessionLocal()
        try:
            pending = get_pending_jobs(session, min_score=min_match_score)
            jobs = [
                {
                    "id": j.id,
                    "title": j.title,
                    "company": j.company,
                    "url": j.url,
                    "match_score": j.match_score,
                    "parsed_skills": j.required_skills or [],
                    "parsed_keywords": [],
                }
                for j in pending
            ]
        finally:
            session.close()

        if not jobs:
            _pipeline_status["apply"]["last_result"] = {
                "status": "completed",
                "message": "No pending jobs found",
                "applied": 0,
            }
            return

        manager = ApplyManager()
        manager.daily_limit = max_applies

        result = manager.run(
            jobs=jobs,
            resume_path=resume_path,
            platform=platform,
            headless=True,
            dry_run=dry_run,
            generate_resume=generate_resume,
        )

        _pipeline_status["apply"]["last_result"] = {
            "status": "completed",
            "stats": result.get("stats", {}),
            "duration": result.get("duration", 0),
        }

    except Exception as e:
        logger.error(f"Apply pipeline failed: {e}")
        _pipeline_status["apply"]["last_result"] = {
            "status": "failed",
            "error": str(e),
        }
    finally:
        _pipeline_status["apply"]["running"] = False


@router.get("/apply/status")
async def apply_status():
    """Get auto-apply pipeline status."""
    return _pipeline_status["apply"]


# ─── One-Shot Tools ──────────────────────────────────

@router.post("/analyze")
async def analyze_text(req: AnalyzeRequest):
    """Analyze text with AI engine (JD parsing + skill matching)."""
    try:
        from ai_engine.jd_parser import parse_jd

        parsed = parse_jd(req.text)
        result = {"parsed": parsed}

        if req.match_with_profile:
            from ai_engine.skill_matcher import match_skills
            from config.profile_loader import load_profile

            profile = load_profile()
            match = match_skills(profile.all_skills_flat, parsed.get("skills", []))
            result["match"] = match

        return result

    except Exception as e:
        raise HTTPException(500, f"Analysis failed: {str(e)}")


@router.post("/generate-resume")
async def generate_resume(req: ResumeRequest):
    """Generate a tailored resume."""
    try:
        from ai_engine.resume_generator import get_generator
        from config.profile_loader import load_profile

        generator = get_generator()
        profile = load_profile()

        result = generator.generate(
            profile=profile,
            jd_skills=req.jd_skills,
            jd_keywords=req.jd_keywords,
            job_title=req.job_title,
            company=req.company,
            job_id=req.job_id,
            use_llm=req.use_llm,
        )

        return {
            "ats_score": result["ats_score"],
            "match_score": result["match_score"],
            "file_path": result["file_path"],
        }

    except Exception as e:
        raise HTTPException(500, f"Resume generation failed: {str(e)}")


@router.post("/score-resume")
async def score_resume(text: str = ""):
    """Score resume text for ATS compatibility."""
    if not text:
        raise HTTPException(400, "Resume text is required")

    try:
        from ai_engine.ats_optimizer import score_resume

        result = score_resume(text)
        return result

    except Exception as e:
        raise HTTPException(500, f"Scoring failed: {str(e)}")
