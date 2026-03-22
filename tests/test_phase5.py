"""
Test Suite — Phase 5: FastAPI Backend
Tests API endpoints using httpx TestClient (no actual browser needed).
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import uuid
import pytest
from fastapi.testclient import TestClient


# ═══════════════════════════════════════════════════════
# FIXTURE — TestClient
# ═══════════════════════════════════════════════════════

@pytest.fixture(scope="module")
def client():
    """Create TestClient for FastAPI app."""
    from backend.app import app
    with TestClient(app) as c:
        yield c


# ═══════════════════════════════════════════════════════
# ROOT & HEALTH ENDPOINTS
# ═══════════════════════════════════════════════════════

class TestSystemEndpoints:
    """Test system-level endpoints."""

    def test_root_endpoint(self, client):
        """Test root returns system info."""
        r = client.get("/")
        assert r.status_code == 200

        data = r.json()
        assert data["status"] == "online"
        assert "AI Job Automation" in data["system"]
        assert data["version"] == "1.0.0"
        print(f"\n🏠 Root: {data}")

    def test_health_check(self, client):
        """Test health endpoint returns component status."""
        r = client.get("/health")
        assert r.status_code == 200

        data = r.json()
        assert "status" in data
        assert "components" in data
        assert "api" in data["components"]
        assert "database" in data["components"]
        print(f"\n💚 Health: {data['status']}, components: {data['components']}")

    def test_health_config(self, client):
        """Test health shows config info."""
        r = client.get("/health")
        data = r.json()
        assert "config" in data
        assert "daily_limit" in data["config"]
        assert data["config"]["daily_limit"] > 0


# ═══════════════════════════════════════════════════════
# JOBS ENDPOINTS
# ═══════════════════════════════════════════════════════

class TestJobsAPI:
    """Test Jobs API endpoints."""

    def test_list_jobs_empty(self, client):
        """Test listing jobs (may be empty initially)."""
        r = client.get("/api/jobs/")
        assert r.status_code == 200

        data = r.json()
        assert "total" in data
        assert "jobs" in data
        assert isinstance(data["jobs"], list)
        print(f"\n📋 Jobs: {data['total']} found")

    def test_list_jobs_with_filters(self, client):
        """Test jobs listing with query params."""
        r = client.get("/api/jobs/?min_score=50&limit=10")
        assert r.status_code == 200
        assert r.json()["total"] >= 0

    def test_list_pending_jobs(self, client):
        """Test pending jobs endpoint."""
        r = client.get("/api/jobs/pending?min_score=50")
        assert r.status_code == 200

        data = r.json()
        assert "total" in data
        assert data["min_score"] == 50.0

    def test_job_stats(self, client):
        """Test job stats endpoint."""
        r = client.get("/api/jobs/stats")
        assert r.status_code == 200

        data = r.json()
        assert "total" in data
        assert "avg_match_score" in data
        print(f"\n📊 Job stats: {data}")

    def test_get_nonexistent_job(self, client):
        """Test 404 for missing job."""
        r = client.get("/api/jobs/99999")
        assert r.status_code == 404

    def test_create_and_get_job(self, client):
        """Test creating and retrieving a job."""
        unique_url = f"https://test.com/job-{uuid.uuid4().hex[:8]}"
        job_data = {
            "title": "ML Engineer",
            "company": "TestCorp",
            "url": unique_url,
            "location": "Remote",
            "platform": "naukri",
            "description": "Build ML models using Python and TensorFlow",
        }

        r = client.post("/api/jobs/", json=job_data)
        assert r.status_code == 200

        data = r.json()
        assert "job_id" in data
        job_id = data["job_id"]

        # Get the created job
        r2 = client.get(f"/api/jobs/{job_id}")
        assert r2.status_code == 200
        assert r2.json()["title"] == "ML Engineer"
        print(f"\n✅ Created and retrieved job #{job_id}")

    def test_create_duplicate_job(self, client):
        """Test that duplicate URL is rejected."""
        dup_url = f"https://test.com/dup-{uuid.uuid4().hex[:8]}"
        # Create first
        client.post("/api/jobs/", json={"title": "Dup", "company": "X", "url": dup_url})
        # Try duplicate
        r = client.post("/api/jobs/", json={"title": "Dup2", "company": "Y", "url": dup_url})
        assert r.status_code == 409

    def test_update_job_status(self, client):
        """Test updating job status."""
        # Create a job first
        unique_url = f"https://test.com/status-{uuid.uuid4().hex[:8]}"
        job_data = {
            "title": "Status Test Job",
            "company": "TestCorp",
            "url": unique_url,
        }
        r = client.post("/api/jobs/", json=job_data)
        job_id = r.json()["job_id"]

        # Update status
        r2 = client.patch(
            f"/api/jobs/{job_id}/status",
            json={"status": "matched"},
        )
        assert r2.status_code == 200

    def test_invalid_status(self, client):
        """Test 400 for invalid status."""
        r = client.get("/api/jobs/?status=invalid_status")
        assert r.status_code == 400


# ═══════════════════════════════════════════════════════
# APPLICATIONS ENDPOINTS
# ═══════════════════════════════════════════════════════

class TestApplicationsAPI:
    """Test Applications API endpoints."""

    def test_list_applications(self, client):
        """Test listing applications."""
        r = client.get("/api/applications/")
        assert r.status_code == 200

        data = r.json()
        assert "total" in data
        assert "applications" in data

    def test_application_stats(self, client):
        """Test application statistics."""
        r = client.get("/api/applications/stats")
        assert r.status_code == 200

        data = r.json()
        assert "total" in data
        assert "today" in data

    def test_today_count(self, client):
        """Test today's application count."""
        r = client.get("/api/applications/today")
        assert r.status_code == 200

        data = r.json()
        assert "today_count" in data
        assert "daily_limit" in data
        assert "remaining" in data
        assert "limit_reached" in data
        print(f"\n📊 Today: {data['today_count']}/{data['daily_limit']}")


# ═══════════════════════════════════════════════════════
# PIPELINE ENDPOINTS
# ═══════════════════════════════════════════════════════

class TestPipelineAPI:
    """Test Pipeline API endpoints."""

    def test_scrape_status(self, client):
        """Test scrape status endpoint."""
        r = client.get("/api/pipeline/scrape/status")
        assert r.status_code == 200

        data = r.json()
        assert "running" in data

    def test_apply_status(self, client):
        """Test apply status endpoint."""
        r = client.get("/api/pipeline/apply/status")
        assert r.status_code == 200

        data = r.json()
        assert "running" in data

    def test_analyze_text(self, client):
        """Test JD analysis endpoint."""
        r = client.post(
            "/api/pipeline/analyze",
            json={
                "text": "Looking for Python developer with TensorFlow experience. "
                        "3+ years of Machine Learning expertise required.",
                "match_with_profile": True,
            },
        )
        assert r.status_code == 200

        data = r.json()
        assert "parsed" in data
        assert "skills" in data["parsed"]
        assert len(data["parsed"]["skills"]) > 0
        print(f"\n🧠 Analyzed: {data['parsed']['skills']}")


# ═══════════════════════════════════════════════════════
# STATISTICS ENDPOINTS
# ═══════════════════════════════════════════════════════

class TestStatsAPI:
    """Test Statistics API endpoints."""

    def test_dashboard_stats(self, client):
        """Test unified dashboard stats."""
        r = client.get("/api/stats/dashboard")
        assert r.status_code == 200

        data = r.json()
        assert "jobs" in data
        assert "applications" in data
        assert "today" in data
        assert "config" in data
        print(f"\n📊 Dashboard: {data}")

    def test_profile_summary(self, client):
        """Test profile summary endpoint."""
        r = client.get("/api/stats/profile")
        assert r.status_code == 200

        data = r.json()
        assert "name" in data
        assert "skills_count" in data
        print(f"\n👤 Profile: {data['name']} ({data['skills_count']} skills)")

    def test_ai_status(self, client):
        """Test AI engine status endpoint."""
        r = client.get("/api/stats/ai-status")
        assert r.status_code == 200

        data = r.json()
        assert "components" in data
        assert "overall" in data
        assert "jd_parser" in data["components"]
        assert "embeddings" in data["components"]
        print(f"\n🤖 AI Status: {data['overall']}")


# ─── Run Tests ────────────────────────────────────────

if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short", "-s"])
