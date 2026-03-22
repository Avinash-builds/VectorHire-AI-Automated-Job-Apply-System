"""
Test Suite — Database & Profile
Phase 0+1 validation tests.
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from database.models import (
    Base, Job, Application, Resume,
    JobStatus, ApplicationStatus, Platform,
)
from database.crud import (
    save_job, get_all_jobs, get_job_by_id,
    save_application, update_application_status,
    get_today_application_count, get_job_stats,
    save_jobs_batch,
)
from config.profile_loader import load_profile, UserProfile


# ─── Fixtures ─────────────────────────────────────────

@pytest.fixture
def db_session():
    """Create a fresh in-memory database for each test."""
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    session = Session()
    yield session
    session.close()


@pytest.fixture
def sample_job_data():
    """Sample job data for testing."""
    return {
        "title": "AI Engineer",
        "company": "TechCorp",
        "location": "Bangalore",
        "platform": Platform.NAUKRI,
        "url": "https://naukri.com/job/12345",
        "description": "Looking for an AI Engineer with Python and ML skills.",
        "required_skills": ["Python", "Machine Learning", "TensorFlow"],
        "experience_required": "2-4 years",
    }


# ─── Database Tests ───────────────────────────────────

class TestJobCRUD:
    """Test Job table operations."""

    def test_save_job(self, db_session, sample_job_data):
        """Test saving a new job."""
        job = save_job(db_session, sample_job_data)
        assert job is not None
        assert job.id == 1
        assert job.title == "AI Engineer"
        assert job.company == "TechCorp"
        assert job.status == JobStatus.NEW

    def test_duplicate_job_skipped(self, db_session, sample_job_data):
        """Test that duplicate URLs are skipped."""
        job1 = save_job(db_session, sample_job_data)
        job2 = save_job(db_session, sample_job_data)
        assert job1 is not None
        assert job2 is None  # Duplicate should return None

    def test_get_all_jobs(self, db_session, sample_job_data):
        """Test getting all jobs."""
        save_job(db_session, sample_job_data)
        jobs = get_all_jobs(db_session)
        assert len(jobs) == 1
        assert jobs[0].title == "AI Engineer"

    def test_get_job_by_id(self, db_session, sample_job_data):
        """Test getting job by ID."""
        saved = save_job(db_session, sample_job_data)
        found = get_job_by_id(db_session, saved.id)
        assert found is not None
        assert found.title == saved.title

    def test_get_nonexistent_job(self, db_session):
        """Test getting a job that doesn't exist."""
        found = get_job_by_id(db_session, 999)
        assert found is None

    def test_batch_save(self, db_session):
        """Test batch saving multiple jobs."""
        jobs_data = [
            {
                "title": f"Job {i}",
                "company": f"Company {i}",
                "platform": Platform.LINKEDIN,
                "url": f"https://linkedin.com/job/{i}",
            }
            for i in range(5)
        ]
        result = save_jobs_batch(db_session, jobs_data)
        assert result["saved"] == 5
        assert result["skipped"] == 0

    def test_job_stats(self, db_session, sample_job_data):
        """Test aggregate statistics."""
        save_job(db_session, sample_job_data)
        stats = get_job_stats(db_session)
        assert stats["total"] == 1


class TestApplicationCRUD:
    """Test Application table operations."""

    def test_save_application(self, db_session, sample_job_data):
        """Test creating an application."""
        job = save_job(db_session, sample_job_data)
        app = save_application(db_session, {
            "job_id": job.id,
            "match_score": 85.5,
            "resume_path": "/resumes/test.pdf",
        })
        assert app is not None
        assert app.job_id == job.id
        assert app.status == ApplicationStatus.PENDING

    def test_update_application_status(self, db_session, sample_job_data):
        """Test updating application status."""
        job = save_job(db_session, sample_job_data)
        app = save_application(db_session, {
            "job_id": job.id,
            "match_score": 80.0,
        })
        updated = update_application_status(
            db_session, app.id, ApplicationStatus.INTERVIEW, "Phone screen scheduled"
        )
        assert updated.status == ApplicationStatus.INTERVIEW
        assert updated.notes == "Phone screen scheduled"


# ─── Profile Tests ────────────────────────────────────

class TestUserProfile:
    """Test profile loading and validation."""

    def test_load_profile(self):
        """Test loading profile from JSON."""
        profile = load_profile()
        assert isinstance(profile, UserProfile)
        assert profile.name != ""

    def test_profile_skills_flat(self):
        """Test flattened skills list."""
        profile = load_profile()
        flat = profile.all_skills_flat
        assert isinstance(flat, list)
        assert len(flat) > 0

    def test_profile_validation(self):
        """Test profile validation report."""
        profile = load_profile()
        result = profile.validate()
        assert "valid" in result
        assert "issues" in result
        assert "stats" in result

    def test_profile_keyword_match(self):
        """Test project keyword matching."""
        profile = load_profile()
        # Should find projects with ML-related keywords
        matched = profile.get_projects_by_keywords(["Machine Learning", "NLP"])
        assert isinstance(matched, list)


# ─── Run Tests ────────────────────────────────────────

if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
