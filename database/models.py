"""
Database Models (SQLAlchemy ORM)
All table definitions for the AI Job Automation System.
"""

from datetime import datetime, timezone
from sqlalchemy import (
    Column, Integer, String, Float, Text, Boolean, DateTime,
    ForeignKey, JSON, Enum as SQLEnum
)
from sqlalchemy.orm import DeclarativeBase, relationship
import enum


class Base(DeclarativeBase):
    """Base class for all models."""
    pass


# ─── Enums ────────────────────────────────────────────

class JobStatus(str, enum.Enum):
    NEW = "new"
    MATCHED = "matched"
    APPLIED = "applied"
    IGNORED = "ignored"
    EXPIRED = "expired"


class ApplicationStatus(str, enum.Enum):
    PENDING = "pending"
    APPLIED = "applied"
    VIEWED = "viewed"
    INTERVIEW = "interview"
    REJECTED = "rejected"
    OFFER = "offer"
    ACCEPTED = "accepted"


class Platform(str, enum.Enum):
    LINKEDIN = "linkedin"
    NAUKRI = "naukri"
    INDEED = "indeed"
    INTERNSHALA = "internshala"
    GLASSDOOR = "glassdoor"
    OTHER = "other"


# ─── Models ───────────────────────────────────────────

class Job(Base):
    """Scraped job listing."""
    __tablename__ = "jobs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    title = Column(String(300), nullable=False, index=True)
    company = Column(String(200), nullable=False, index=True)
    location = Column(String(200), default="")
    platform = Column(SQLEnum(Platform), nullable=False, index=True)
    url = Column(String(500), unique=True, nullable=False)
    description = Column(Text, default="")
    required_skills = Column(JSON, default=list)
    preferred_skills = Column(JSON, default=list)
    experience_required = Column(String(100), default="")
    salary_range = Column(String(100), default="")
    job_type = Column(String(50), default="")  # Full-time, Intern, etc.
    posted_date = Column(String(50), default="")
    match_score = Column(Float, default=0.0)
    matched_skills = Column(JSON, default=list)
    missing_skills = Column(JSON, default=list)
    status = Column(SQLEnum(JobStatus), default=JobStatus.NEW, index=True)
    embedding = Column(JSON, default=None)  # Store vector embedding
    scraped_at = Column(
        DateTime, default=lambda: datetime.now(timezone.utc)
    )
    updated_at = Column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    # Relationships
    applications = relationship(
        "Application", back_populates="job", cascade="all, delete-orphan"
    )
    resumes = relationship(
        "Resume", back_populates="job", cascade="all, delete-orphan"
    )

    def __repr__(self):
        return f"Job(id={self.id}, title='{self.title}', company='{self.company}', score={self.match_score})"


class Application(Base):
    """Track job applications."""
    __tablename__ = "applications"

    id = Column(Integer, primary_key=True, autoincrement=True)
    job_id = Column(Integer, ForeignKey("jobs.id"), nullable=False, index=True)
    resume_path = Column(String(500), default="")
    cover_letter_path = Column(String(500), default="")
    match_score = Column(Float, default=0.0)
    status = Column(
        SQLEnum(ApplicationStatus),
        default=ApplicationStatus.PENDING,
        index=True,
    )
    applied_at = Column(DateTime, default=None)
    notes = Column(Text, default="")
    follow_up_date = Column(DateTime, default=None)
    response_received = Column(Boolean, default=False)
    error_log = Column(Text, default="")  # Store error if apply failed
    created_at = Column(
        DateTime, default=lambda: datetime.now(timezone.utc)
    )
    updated_at = Column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    # Relationships
    job = relationship("Job", back_populates="applications")

    def __repr__(self):
        return f"Application(id={self.id}, job_id={self.job_id}, status='{self.status.value}')"


class Resume(Base):
    """Generated resumes."""
    __tablename__ = "resumes"

    id = Column(Integer, primary_key=True, autoincrement=True)
    job_id = Column(Integer, ForeignKey("jobs.id"), nullable=False, index=True)
    content = Column(JSON, default=dict)  # Structured resume data
    pdf_path = Column(String(500), default="")
    docx_path = Column(String(500), default="")
    ats_score = Column(Float, default=0.0)
    ats_suggestions = Column(JSON, default=list)
    keywords_used = Column(JSON, default=list)
    version = Column(Integer, default=1)
    is_active = Column(Boolean, default=True)  # Latest version flag
    generated_at = Column(
        DateTime, default=lambda: datetime.now(timezone.utc)
    )

    # Relationships
    job = relationship("Job", back_populates="resumes")

    def __repr__(self):
        return f"Resume(id={self.id}, job_id={self.job_id}, ats_score={self.ats_score})"


class CoverLetter(Base):
    """Generated cover letters."""
    __tablename__ = "cover_letters"

    id = Column(Integer, primary_key=True, autoincrement=True)
    job_id = Column(Integer, ForeignKey("jobs.id"), nullable=False, index=True)
    content = Column(Text, default="")
    pdf_path = Column(String(500), default="")
    generated_at = Column(
        DateTime, default=lambda: datetime.now(timezone.utc)
    )

    def __repr__(self):
        return f"CoverLetter(id={self.id}, job_id={self.job_id})"


class InterviewQuestion(Base):
    """Predicted interview questions per job."""
    __tablename__ = "interview_questions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    job_id = Column(Integer, ForeignKey("jobs.id"), nullable=False, index=True)
    question = Column(Text, nullable=False)
    category = Column(String(50), default="technical")  # technical/behavioral/role
    suggested_answer = Column(Text, default="")
    generated_at = Column(
        DateTime, default=lambda: datetime.now(timezone.utc)
    )


class JobSearchLog(Base):
    """Track scraper runs for analytics."""
    __tablename__ = "search_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    platform = Column(SQLEnum(Platform), nullable=False)
    search_query = Column(String(200), default="")
    jobs_found = Column(Integer, default=0)
    jobs_new = Column(Integer, default=0)
    jobs_duplicate = Column(Integer, default=0)
    errors = Column(Integer, default=0)
    duration_seconds = Column(Float, default=0.0)
    started_at = Column(
        DateTime, default=lambda: datetime.now(timezone.utc)
    )
    completed_at = Column(DateTime, default=None)

    def __repr__(self):
        return f"SearchLog(platform={self.platform.value}, found={self.jobs_found})"


class DailyStats(Base):
    """Daily pipeline statistics for dashboard."""
    __tablename__ = "daily_stats"

    id = Column(Integer, primary_key=True, autoincrement=True)
    date = Column(String(10), unique=True, nullable=False)  # YYYY-MM-DD
    jobs_scraped = Column(Integer, default=0)
    jobs_matched = Column(Integer, default=0)
    resumes_generated = Column(Integer, default=0)
    applications_sent = Column(Integer, default=0)
    interviews_received = Column(Integer, default=0)
    avg_match_score = Column(Float, default=0.0)
    pipeline_duration = Column(Float, default=0.0)
    errors = Column(Integer, default=0)
