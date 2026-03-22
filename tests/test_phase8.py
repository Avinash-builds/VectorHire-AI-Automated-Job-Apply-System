"""
Test Suite — Phase 8: Advanced Features
Tests interview question predictor and application analytics.
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest


# ═══════════════════════════════════════════════════════
# INTERVIEW PREDICTOR TESTS
# ═══════════════════════════════════════════════════════

class TestInterviewPredictor:
    """Test interview question prediction."""

    def test_predictor_init(self):
        """Test predictor initializes."""
        from ai_engine.interview_predictor import get_predictor

        predictor = get_predictor()
        assert predictor is not None
        print("\n🎓 Interview predictor initialized")

    def test_predict_basic(self):
        """Test basic question prediction."""
        from ai_engine.interview_predictor import predict_questions

        result = predict_questions(
            jd_skills=["Python", "TensorFlow", "Machine Learning"],
            job_title="ML Engineer",
            company="Google",
        )

        assert "questions" in result
        assert "preparation_tips" in result
        assert "focus_areas" in result
        assert "total" in result
        assert result["total"] > 0
        print(f"\n📋 Predicted {result['total']} questions")

    def test_predict_includes_behavioral(self):
        """Test that behavioral questions are always included."""
        from ai_engine.interview_predictor import predict_questions

        result = predict_questions(jd_skills=["Python"])

        categories = [q["category"] for q in result["questions"]]
        assert "Behavioral" in categories
        behavioral = [q for q in result["questions"] if q["category"] == "Behavioral"]
        assert len(behavioral) >= 2

    def test_predict_skill_specific(self):
        """Test skill-specific questions are generated."""
        from ai_engine.interview_predictor import predict_questions

        result = predict_questions(
            jd_skills=["Python", "Docker", "SQL"],
        )

        categories = [q["category"] for q in result["questions"]]
        has_skill = any("Python" in c or "Docker" in c or "SQL" in c for c in categories)
        assert has_skill
        print(f"\n🔧 Categories: {set(categories)}")

    def test_predict_gap_skills(self):
        """Test that gap skills are highlighted."""
        from ai_engine.interview_predictor import predict_questions

        result = predict_questions(
            jd_skills=["Python", "Kubernetes"],
            matched_skills=["Python"],
            missing_skills=["Kubernetes"],
        )

        gap_questions = [q for q in result["questions"] if q.get("is_gap")]
        assert result["gap_questions"] >= 1
        print(f"\n⚠️ Gap questions: {result['gap_questions']}")

    def test_predict_senior_role(self):
        """Test senior roles get system design questions."""
        from ai_engine.interview_predictor import predict_questions

        result = predict_questions(
            jd_skills=["Python"],
            job_title="Senior ML Engineer",
        )

        categories = [q["category"] for q in result["questions"]]
        assert "System Design" in categories

    def test_predict_tips(self):
        """Test preparation tips are generated."""
        from ai_engine.interview_predictor import predict_questions

        result = predict_questions(
            jd_skills=["Python", "TensorFlow"],
            matched_skills=["Python"],
            missing_skills=["TensorFlow"],
            company="OpenAI",
        )

        tips = result["preparation_tips"]
        assert len(tips) >= 3
        # Should mention the company
        assert any("OpenAI" in t for t in tips)
        # Should mention gap skills
        assert any("gap" in t.lower() or "TensorFlow" in t for t in tips)

    def test_predict_max_questions(self):
        """Test max_questions limit."""
        from ai_engine.interview_predictor import predict_questions

        result = predict_questions(
            jd_skills=["Python", "TensorFlow", "Docker", "SQL", "AWS"],
            max_questions=5,
        )
        assert result["total"] <= 5

    def test_predict_domain_mapping(self):
        """Test domain detection from job title."""
        from ai_engine.interview_predictor import InterviewPredictor

        predictor = InterviewPredictor()
        assert predictor._map_domain("", "ML Engineer") == "domain_ml"
        assert predictor._map_domain("", "Data Scientist") == "domain_data"
        assert predictor._map_domain("", "Backend Developer") == "domain_backend"
        assert predictor._map_domain("ml", "Engineer") == "domain_ml"


# ═══════════════════════════════════════════════════════
# APPLICATION ANALYTICS TESTS
# ═══════════════════════════════════════════════════════

class TestApplicationAnalytics:
    """Test analytics engine."""

    def test_analytics_init(self):
        """Test analytics initializes."""
        from ai_engine.analytics import get_analytics

        analytics = get_analytics()
        assert analytics is not None

    def test_skill_demand_report(self):
        """Test skill demand analysis."""
        from ai_engine.analytics import get_analytics
        from database.connection import SessionLocal

        analytics = get_analytics()
        session = SessionLocal()
        try:
            result = analytics.skill_demand_report(session)
            assert "top_skills" in result
            assert "matched_rate" in result
            assert "gap_skills" in result
            assert "total_jobs_analyzed" in result
            print(f"\n📊 Analyzed {result['total_jobs_analyzed']} jobs")
        finally:
            session.close()

    def test_platform_performance(self):
        """Test platform comparison."""
        from ai_engine.analytics import get_analytics
        from database.connection import SessionLocal

        analytics = get_analytics()
        session = SessionLocal()
        try:
            result = analytics.platform_performance(session)
            assert "platforms" in result
            assert "best_platform" in result
            print(f"\n🌐 Best platform: {result['best_platform']}")
        finally:
            session.close()

    def test_application_funnel(self):
        """Test funnel analysis."""
        from ai_engine.analytics import get_analytics
        from database.connection import SessionLocal

        analytics = get_analytics()
        session = SessionLocal()
        try:
            result = analytics.application_funnel(session)
            assert "total" in result
            assert "stages" in result
            assert "conversion_rates" in result
            assert "success_rate" in result
        finally:
            session.close()

    def test_match_distribution(self):
        """Test match score distribution."""
        from ai_engine.analytics import get_analytics
        from database.connection import SessionLocal

        analytics = get_analytics()
        session = SessionLocal()
        try:
            result = analytics.match_score_distribution(session)
            assert "total" in result
            assert "distribution" in result
            assert "avg" in result
        finally:
            session.close()

    def test_weekly_progress(self):
        """Test weekly progress report."""
        from ai_engine.analytics import get_analytics
        from database.connection import SessionLocal

        analytics = get_analytics()
        session = SessionLocal()
        try:
            result = analytics.weekly_progress(session)
            assert "weeks" in result
            assert "trend" in result
            assert len(result["weeks"]) == 4
        finally:
            session.close()

    def test_full_report(self):
        """Test complete analytics report."""
        from ai_engine.analytics import get_analytics
        from database.connection import SessionLocal

        analytics = get_analytics()
        session = SessionLocal()
        try:
            report = analytics.generate_full_report(session)
            assert "generated_at" in report
            assert "skill_demand" in report
            assert "platform_performance" in report
            assert "application_funnel" in report
            assert "match_distribution" in report
            assert "weekly_progress" in report
            print(f"\n📊 Full report generated: {list(report.keys())}")
        finally:
            session.close()


# ═══════════════════════════════════════════════════════
# INTEGRATION TESTS
# ═══════════════════════════════════════════════════════

class TestAdvancedIntegration:
    """Test integration between advanced features and existing system."""

    def test_predict_from_skill_match(self):
        """Test prediction using real skill matcher output."""
        from ai_engine.skill_matcher import match_skills
        from ai_engine.interview_predictor import predict_questions
        from config.profile_loader import load_profile

        profile = load_profile()
        jd_skills = ["Python", "TensorFlow", "Docker", "Kubernetes", "AWS"]
        match = match_skills(profile.all_skills_flat, jd_skills)

        result = predict_questions(
            jd_skills=jd_skills,
            matched_skills=match.get("matched_skills", []),
            missing_skills=match.get("missing", []),
            job_title="Senior ML Engineer",
            company="Google",
        )

        assert result["total"] > 0
        assert len(result["preparation_tips"]) > 0
        print(
            f"\n🔗 Integration: {match['score']:.0f}% match → "
            f"{result['total']} questions ({result['gap_questions']} gaps)"
        )

    def test_analytics_after_api_job_creation(self):
        """Test analytics work with API-created jobs."""
        from ai_engine.analytics import get_analytics
        from database.connection import SessionLocal

        analytics = get_analytics()
        session = SessionLocal()
        try:
            report = analytics.generate_full_report(session)
            # Should run without error regardless of data
            assert report is not None
        finally:
            session.close()


# ─── Run Tests ────────────────────────────────────────

if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short", "-s"])
