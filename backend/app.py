"""
FastAPI Application — AI Job Automation System Backend
Provides REST API endpoints for jobs, applications, pipeline control, and stats.
"""

from pathlib import Path
from contextlib import asynccontextmanager
from fastapi import FastAPI, Depends, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, HTMLResponse, FileResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session
from loguru import logger

from config.settings import settings
from database.connection import engine, SessionLocal
from database.models import Base


# ─── Database Lifecycle ──────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Create tables on startup, cleanup on shutdown."""
    Base.metadata.create_all(bind=engine)
    logger.info("✅ Database tables created/verified")
    yield
    logger.info("🔒 Application shutting down")


# ─── FastAPI App ─────────────────────────────────────

app = FastAPI(
    title="AI Job Automation System",
    description=(
        "🚀 Intelligent job scraping, AI-powered matching, "
        "ATS optimization, and automated application system."
    ),
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc",
)

# CORS — allow Streamlit & any frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ─── Database Dependency ─────────────────────────────

def get_db():
    """Get database session (dependency injection)."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# ─── Health Check ────────────────────────────────────

@app.get("/", tags=["System"], response_class=HTMLResponse)
async def root():
    """Serve the web frontend."""
    index_path = Path(__file__).parent.parent / "static" / "index.html"
    if index_path.exists():
        return HTMLResponse(content=index_path.read_text(), status_code=200)
    return HTMLResponse(content="<h1>VectorHire API</h1><p>Visit <a href='/docs'>/docs</a></p>")


@app.get("/health", tags=["System"])
async def health_check(db: Session = Depends(get_db)):
    """Detailed health check with component status."""
    components = {
        "api": "ok",
        "database": "ok",
        "ai_engine": "ok",
    }

    # Check database
    try:
        from sqlalchemy import text
        db.execute(text("SELECT 1"))
    except Exception:
        components["database"] = "error"

    # Check AI engine
    try:
        from ai_engine.embeddings import get_engine
        engine = get_engine()
        components["ai_engine"] = "ok" if engine else "degraded"
    except Exception:
        components["ai_engine"] = "degraded"

    overall = "healthy" if all(v == "ok" for v in components.values()) else "degraded"

    return {
        "status": overall,
        "components": components,
        "config": {
            "daily_limit": settings.auto_apply.daily_limit,
            "min_match_score": settings.auto_apply.min_match_score,
            "dry_run": settings.auto_apply.dry_run,
        },
    }


# ─── Static Files ───────────────────────────────────

static_dir = Path(__file__).parent.parent / "static"
if static_dir.exists():
    app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")

# ─── Register Routers ───────────────────────────────

from backend.routes.jobs import router as jobs_router
from backend.routes.applications import router as applications_router
from backend.routes.pipeline import router as pipeline_router
from backend.routes.stats import router as stats_router
from backend.routes.flow import router as flow_router

app.include_router(jobs_router, prefix="/api/jobs", tags=["Jobs"])
app.include_router(applications_router, prefix="/api/applications", tags=["Applications"])
app.include_router(pipeline_router, prefix="/api/pipeline", tags=["Pipeline"])
app.include_router(stats_router, prefix="/api/stats", tags=["Statistics"])
app.include_router(flow_router, prefix="/api/flow", tags=["Pipeline Flow"])


# ─── Error Handlers ─────────────────────────────────

@app.exception_handler(Exception)
async def global_exception_handler(request, exc):
    logger.error(f"Unhandled error: {exc}")
    return JSONResponse(
        status_code=500,
        content={"error": "Internal server error", "detail": str(exc)},
    )
