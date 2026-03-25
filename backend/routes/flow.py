"""
Unified Pipeline Flow API — Connects the entire automation flow
Job Scraper → JD Analyzer → Skill Matcher → Resume Generator → Resume Optimizer → Auto Apply → Dashboard
"""

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from pydantic import BaseModel
from loguru import logger
from datetime import datetime
import json

router = APIRouter()


# ─── Request/Response Models ─────────────────────────

class JDAnalyzeRequest(BaseModel):
    jd_text: str
    use_gemini: bool = True


class SkillMatchRequest(BaseModel):
    jd_skills: list[str]
    use_gemini: bool = True


class ResumeGenRequest(BaseModel):
    jd_data: dict
    matched_skills: list[str] = []
    missing_skills: list[str] = []


class ResumeOptimizeRequest(BaseModel):
    resume_text: str
    jd_text: str
    use_gemini: bool = True


class FullPipelineRequest(BaseModel):
    jd_text: str
    use_gemini: bool = True
    generate_resume: bool = True
    generate_cover_letter: bool = True
    predict_interview: bool = False
    auto_apply: bool = False
    dry_run: bool = True


class PipelineStepResult(BaseModel):
    step: str
    status: str
    data: dict = {}
    duration_ms: int = 0


# ─── Helper: Get DB Session ─────────────────────────

def get_db():
    from database.connection import SessionLocal
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ─── Step 1: Analyze JD ─────────────────────────────

@router.post("/analyze-jd")
async def analyze_jd(req: JDAnalyzeRequest):
    """Step 1: Analyze job description."""
    import time
    start = time.time()

    result = {}

    # Try Gemini first if requested
    if req.use_gemini:
        try:
            from ai_engine.gemini_ai import get_gemini
            gemini = get_gemini()
            if gemini.available:
                result = gemini.analyze_jd(req.jd_text)
                if result:
                    result["_engine"] = "gemini"
        except Exception as e:
            logger.warning(f"Gemini JD analysis failed: {e}")

    # Fallback to local parser
    if not result:
        try:
            from ai_engine.jd_parser import parse_jd
            parsed = parse_jd(req.jd_text)
            exp = parsed.get("experience", "")
            if isinstance(exp, dict):
                exp = exp.get("years", str(exp))
            result = {
                "title": parsed.get("title", ""),
                "company": parsed.get("company", ""),
                "skills": parsed.get("skills", []),
                "tools": parsed.get("tools", []),
                "keywords": parsed.get("keywords", []),
                "experience_required": str(exp) if exp else "",
                "summary": req.jd_text[:200],
                "_engine": "local",
            }
        except Exception as e:
            logger.error(f"Local JD parse failed: {e}")
            raise HTTPException(500, f"JD analysis failed: {e}")

    duration = int((time.time() - start) * 1000)
    return {
        "step": "jd_analysis",
        "status": "success",
        "data": result,
        "duration_ms": duration,
    }


# ─── Step 2: Skill Matching ─────────────────────────

@router.post("/match-skills")
async def match_skills(req: SkillMatchRequest):
    """Step 2: Match user skills against JD requirements."""
    import time
    start = time.time()

    from config.profile_loader import load_profile
    profile = load_profile()
    user_skills = profile.all_skills_flat

    result = {}

    if req.use_gemini:
        try:
            from ai_engine.gemini_ai import get_gemini
            gemini = get_gemini()
            if gemini.available:
                result = gemini.match_skills(user_skills, req.jd_skills)
                if result:
                    result["_engine"] = "gemini"
                    result["user_skills"] = user_skills
        except Exception as e:
            logger.warning(f"Gemini skill match failed: {e}")

    if not result:
        try:
            from ai_engine.skill_matcher import match_skills as local_match
            match = local_match(user_skills, req.jd_skills)
            result = {
                "matched_skills": match.get("matched_skills", []),
                "missing_skills": match.get("missing", []),
                "match_score": match.get("score", 0),
                "user_skills": user_skills,
                "_engine": "local",
            }
        except Exception as e:
            raise HTTPException(500, f"Skill matching failed: {e}")

    duration = int((time.time() - start) * 1000)
    return {
        "step": "skill_matching",
        "status": "success",
        "data": result,
        "duration_ms": duration,
    }


# ─── Step 3: Generate Resume ────────────────────────

@router.post("/generate-resume")
async def generate_resume(req: ResumeGenRequest):
    """Step 3: Generate ATS-optimized resume."""
    import time
    start = time.time()

    from config.profile_loader import load_profile
    profile = load_profile()

    result = {}

    try:
        from ai_engine.gemini_ai import get_gemini
        gemini = get_gemini()
        if gemini.available:
            profile_dict = {
                "name": profile.full_name,
                "email": profile.email,
                "phone": profile.phone,
                "skills": profile.all_skills_flat,
                "experience": profile.experience,
                "education": profile.education,
                "projects": profile.projects,
            }
            result = gemini.generate_resume_content(profile_dict, req.jd_data)
            if result:
                result["_engine"] = "gemini"
    except Exception as e:
        logger.warning(f"Gemini resume gen failed: {e}")

    if not result:
        try:
            from ai_engine.resume_generator import generate_resume
            resume = generate_resume(
                profile=profile,
                jd_skills=req.jd_data.get("skills", []),
                matched_skills=req.matched_skills,
            )
            result = {
                "html": resume.get("html", ""),
                "sections": resume.get("sections", {}),
                "_engine": "local",
            }
        except Exception as e:
            raise HTTPException(500, f"Resume generation failed: {e}")

    duration = int((time.time() - start) * 1000)
    return {
        "step": "resume_generation",
        "status": "success",
        "data": result,
        "duration_ms": duration,
    }


# ─── Step 4: Optimize Resume (ATS) ──────────────────

@router.post("/optimize-resume")
async def optimize_resume(req: ResumeOptimizeRequest):
    """Step 4: Score and optimize resume for ATS."""
    import time
    start = time.time()

    result = {}

    if req.use_gemini:
        try:
            from ai_engine.gemini_ai import get_gemini
            gemini = get_gemini()
            if gemini.available:
                result = gemini.optimize_resume(req.resume_text, req.jd_text)
                if result:
                    result["_engine"] = "gemini"
        except Exception as e:
            logger.warning(f"Gemini ATS optimization failed: {e}")

    if not result:
        try:
            from ai_engine.ats_optimizer import score_resume
            score = score_resume(req.resume_text, req.jd_text)
            result = {
                "ats_score": score.get("ats_score", 0),
                "grade": score.get("grade", "N/A"),
                "suggestions": score.get("suggestions", []),
                "keyword_matches": score.get("keyword_matches", []),
                "_engine": "local",
            }
        except Exception as e:
            raise HTTPException(500, f"ATS optimization failed: {e}")

    duration = int((time.time() - start) * 1000)
    return {
        "step": "resume_optimization",
        "status": "success",
        "data": result,
        "duration_ms": duration,
    }


# ─── Step 5: Full Pipeline ──────────────────────────

@router.post("/run")
async def run_full_pipeline(req: FullPipelineRequest):
    """Run the full pipeline: JD → Skills → Resume → Optimize → (Apply)."""
    import time

    pipeline_start = time.time()
    steps = []
    pipeline_data = {}

    # ── Step 1: Analyze JD ──
    try:
        step_start = time.time()
        jd_req = JDAnalyzeRequest(jd_text=req.jd_text, use_gemini=req.use_gemini)
        jd_result = await analyze_jd(jd_req)
        jd_data = jd_result["data"]
        pipeline_data["jd_analysis"] = jd_data
        steps.append({
            "step": "JD Analysis",
            "status": "✅",
            "engine": jd_data.get("_engine", "unknown"),
            "skills_found": len(jd_data.get("skills", [])),
            "duration_ms": int((time.time() - step_start) * 1000),
        })
    except Exception as e:
        steps.append({"step": "JD Analysis", "status": "❌", "error": str(e)})
        return {"steps": steps, "status": "failed", "error": str(e)}

    # ── Step 2: Skill Matching ──
    try:
        step_start = time.time()
        jd_skills = jd_data.get("skills", [])
        match_req = SkillMatchRequest(jd_skills=jd_skills, use_gemini=req.use_gemini)
        match_result = await match_skills(match_req)
        match_data = match_result["data"]
        pipeline_data["skill_matching"] = match_data
        steps.append({
            "step": "Skill Matching",
            "status": "✅",
            "engine": match_data.get("_engine", "unknown"),
            "match_score": match_data.get("match_score", 0),
            "matched": len(match_data.get("matched_skills", [])),
            "missing": len(match_data.get("missing_skills", [])),
            "duration_ms": int((time.time() - step_start) * 1000),
        })
    except Exception as e:
        steps.append({"step": "Skill Matching", "status": "❌", "error": str(e)})

    # ── Step 3: Generate Resume ──
    if req.generate_resume:
        try:
            step_start = time.time()
            resume_req = ResumeGenRequest(
                jd_data=jd_data,
                matched_skills=match_data.get("matched_skills", []),
                missing_skills=match_data.get("missing_skills", []),
            )
            resume_result = await generate_resume(resume_req)
            pipeline_data["resume"] = resume_result["data"]
            steps.append({
                "step": "Resume Generation",
                "status": "✅",
                "engine": resume_result["data"].get("_engine", "unknown"),
                "duration_ms": int((time.time() - step_start) * 1000),
            })
        except Exception as e:
            steps.append({"step": "Resume Generation", "status": "❌", "error": str(e)})

    # ── Step 4: ATS Optimization ──
    try:
        step_start = time.time()
        resume_text = json.dumps(pipeline_data.get("resume", {}))
        opt_req = ResumeOptimizeRequest(
            resume_text=resume_text[:2000],
            jd_text=req.jd_text[:2000],
            use_gemini=req.use_gemini,
        )
        opt_result = await optimize_resume(opt_req)
        pipeline_data["optimization"] = opt_result["data"]
        steps.append({
            "step": "ATS Optimization",
            "status": "✅",
            "engine": opt_result["data"].get("_engine", "unknown"),
            "ats_score": opt_result["data"].get("ats_score", 0),
            "grade": opt_result["data"].get("grade", "N/A"),
            "duration_ms": int((time.time() - step_start) * 1000),
        })
    except Exception as e:
        steps.append({"step": "ATS Optimization", "status": "❌", "error": str(e)})

    # ── Step 5: Cover Letter ──
    if req.generate_cover_letter:
        try:
            step_start = time.time()
            from ai_engine.gemini_ai import get_gemini
            from config.profile_loader import load_profile
            gemini = get_gemini()
            profile = load_profile()

            if gemini.available:
                cover_letter = gemini.generate_cover_letter(
                    {"name": profile.full_name, "skills": profile.all_skills_flat},
                    jd_data,
                )
            else:
                from ai_engine.cover_letter import generate_cover_letter
                cover_letter = generate_cover_letter(
                    profile=profile,
                    jd_skills=jd_data.get("skills", []),
                    company=jd_data.get("company", "the company"),
                    role=jd_data.get("title", "this role"),
                )

            pipeline_data["cover_letter"] = cover_letter
            steps.append({
                "step": "Cover Letter",
                "status": "✅",
                "engine": "gemini" if gemini.available else "local",
                "length": len(cover_letter),
                "duration_ms": int((time.time() - step_start) * 1000),
            })
        except Exception as e:
            steps.append({"step": "Cover Letter", "status": "❌", "error": str(e)})

    # ── Step 6: Interview Prep ──
    if req.predict_interview:
        try:
            step_start = time.time()
            from ai_engine.gemini_ai import get_gemini
            gemini = get_gemini()
            if gemini.available:
                interview = gemini.predict_interview_questions(
                    jd_data, match_data.get("matched_skills", [])
                )
            else:
                from ai_engine.interview_predictor import predict_questions
                interview = predict_questions(
                    jd_skills=jd_data.get("skills", []),
                    matched_skills=match_data.get("matched_skills", []),
                    missing_skills=match_data.get("missing_skills", []),
                    job_title=jd_data.get("title", ""),
                )
            pipeline_data["interview"] = interview
            steps.append({
                "step": "Interview Prep",
                "status": "✅",
                "questions": len(interview.get("technical_questions", interview.get("questions", []))),
                "duration_ms": int((time.time() - step_start) * 1000),
            })
        except Exception as e:
            steps.append({"step": "Interview Prep", "status": "❌", "error": str(e)})

    total_duration = int((time.time() - pipeline_start) * 1000)

    return {
        "status": "success",
        "steps": steps,
        "pipeline_data": pipeline_data,
        "total_duration_ms": total_duration,
        "timestamp": datetime.now().isoformat(),
    }


# ─── Dashboard Stats ────────────────────────────────

@router.get("/dashboard-stats")
async def get_dashboard_stats(db: Session = Depends(get_db)):
    """Get stats for the web dashboard."""
    try:
        from database.crud import get_job_stats, get_application_stats
        job_stats = get_job_stats(db)
        app_stats = get_application_stats(db)

        # Analytics
        from ai_engine.analytics import get_analytics
        analytics = get_analytics()
        platform = analytics.platform_performance(db)
        funnel = analytics.application_funnel(db)

        return {
            "jobs": job_stats,
            "applications": app_stats,
            "platforms": platform,
            "funnel": funnel,
            "timestamp": datetime.now().isoformat(),
        }
    except Exception as e:
        return {"error": str(e), "jobs": {}, "applications": {}}


@router.get("/profile")
async def get_profile():
    """Get user profile for the web app."""
    try:
        from config.profile_loader import load_profile
        profile = load_profile()
        return {
            "name": profile.full_name,
            "email": profile.email,
            "phone": profile.phone,
            "skills": profile.all_skills_flat,
            "experience": profile.experience,
            "education": profile.education,
            "projects": profile.projects,
        }
    except Exception as e:
        return {"name": "User", "skills": [], "error": str(e)}
