"""
Test Suite — Phase 6: Streamlit Dashboard
Tests dashboard data loading, page rendering functions, and component availability.
Note: Streamlit UI tests use mock data to avoid launching a browser.
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest


# ═══════════════════════════════════════════════════════
# DASHBOARD DATA TESTS
# ═══════════════════════════════════════════════════════

class TestDashboardData:
    """Test dashboard data loading functions."""

    def test_dashboard_data_loads(self):
        """Test that dashboard data loads from database."""
        from database.connection import SessionLocal
        from database.crud import get_job_stats, get_application_stats

        session = SessionLocal()
        try:
            job_stats = get_job_stats(session)
            app_stats = get_application_stats(session)

            assert "total" in job_stats
            assert "by_status" in job_stats
            assert "avg_match_score" in job_stats
            assert "total" in app_stats
            assert "today" in app_stats
            print(f"\n📊 Dashboard data: {job_stats['total']} jobs, {app_stats['total']} apps")
        finally:
            session.close()

    def test_profile_loads_for_dashboard(self):
        """Test that user profile loads for sidebar."""
        from config.profile_loader import load_profile

        profile = load_profile()
        assert profile.name
        assert hasattr(profile, "all_skills_flat")
        assert isinstance(profile.all_skills_flat, list)
        print(f"\n👤 Profile: {profile.name} ({len(profile.all_skills_flat)} skills)")

    def test_settings_accessible(self):
        """Test that settings are available for dashboard."""
        from config.settings import settings

        assert settings.auto_apply.daily_limit > 0
        assert settings.auto_apply.min_match_score > 0
        assert settings.auto_apply.cooldown_seconds > 0
        assert isinstance(settings.auto_apply.dry_run, bool)
        print(f"\n⚙️ Settings: limit={settings.auto_apply.daily_limit}, "
              f"min_score={settings.auto_apply.min_match_score}%")


# ═══════════════════════════════════════════════════════
# STREAMLIT IMPORT TESTS
# ═══════════════════════════════════════════════════════

class TestStreamlitImports:
    """Test that all dashboard dependencies are available."""

    def test_streamlit_importable(self):
        """Test streamlit can be imported."""
        import streamlit as st
        assert hasattr(st, "set_page_config")
        print(f"\n📦 Streamlit: {st.__version__}")

    def test_plotly_importable(self):
        """Test plotly for charts."""
        import plotly.express as px
        import plotly.graph_objects as go
        assert hasattr(go, "Figure")
        assert hasattr(go, "Pie")
        assert hasattr(go, "Bar")
        assert hasattr(go, "Funnel")
        assert hasattr(go, "Indicator")

    def test_pandas_importable(self):
        """Test pandas for data tables."""
        import pandas as pd
        df = pd.DataFrame({"title": ["A", "B"], "score": [90, 80]})
        assert len(df) == 2


# ═══════════════════════════════════════════════════════
# DASHBOARD MODULE TESTS
# ═══════════════════════════════════════════════════════

class TestDashboardModule:
    """Test the dashboard.py module can be imported."""

    def test_dashboard_importable(self):
        """Test dashboard module imports without error."""
        # We can't call st functions outside streamlit context,
        # but we can verify the module structure
        import importlib
        spec = importlib.util.find_spec("dashboard")
        # Module should exist at project root
        assert spec is not None or os.path.exists(
            os.path.join(
                os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                "dashboard.py"
            )
        )
        print("\n✅ dashboard.py found")

    def test_ai_tools_available(self):
        """Test AI engine tools that dashboard uses."""
        from ai_engine.jd_parser import parse_jd
        from ai_engine.skill_matcher import match_skills
        from ai_engine.ats_optimizer import score_resume

        # JD Parser
        result = parse_jd("Looking for Python developer with TensorFlow experience")
        assert "skills" in result
        assert len(result["skills"]) > 0

        # Skill Matcher
        match = match_skills(["python", "tensorflow"], ["python", "pytorch"])
        assert "score" in match
        assert match["score"] > 0

        print(f"\n🧠 AI tools: parser={len(result['skills'])} skills, "
              f"matcher={match['score']:.0f}%")

    def test_ats_scorer_for_dashboard(self):
        """Test ATS scorer (used in AI tools page)."""
        from ai_engine.ats_optimizer import score_resume

        test_resume = """
        Senior Machine Learning Engineer with 5+ years of experience.
        Developed and deployed production ML models using Python, TensorFlow, and PyTorch.
        Led a team of 3 engineers. Reduced model inference time by 40%.
        Skills: Python, TensorFlow, PyTorch, Docker, Kubernetes, SQL, Git.
        Education: M.Tech in Computer Science from IIT Delhi.
        Implemented CI/CD pipelines. Managed AWS infrastructure.
        """

        result = score_resume(test_resume, jd_skills=["Python", "TensorFlow", "Machine Learning"])
        assert "ats_score" in result
        assert "grade" in result
        assert result["ats_score"] > 0
        print(f"\n📊 ATS Score: {result['ats_score']:.0f}% (Grade: {result['grade']})")


# ═══════════════════════════════════════════════════════
# CHART DATA TESTS
# ═══════════════════════════════════════════════════════

class TestChartData:
    """Test that chart data structures are correct."""

    def test_job_stats_chart_data(self):
        """Test job stats can be used for Plotly charts."""
        from database.connection import SessionLocal
        from database.crud import get_job_stats

        session = SessionLocal()
        try:
            stats = get_job_stats(session)

            by_status = stats.get("by_status", {})
            assert isinstance(by_status, dict)

            by_platform = stats.get("by_platform", {})
            assert isinstance(by_platform, dict)

            # These should be convertible to chart labels/values
            labels = list(by_status.keys())
            values = list(by_status.values())
            assert isinstance(labels, list)
            assert isinstance(values, list)
        finally:
            session.close()

    def test_plotly_chart_creation(self):
        """Test Plotly chart objects can be created."""
        import plotly.graph_objects as go

        # Pie chart
        fig = go.Figure(data=[go.Pie(
            labels=["new", "matched", "applied"],
            values=[10, 5, 3],
            hole=0.5,
        )])
        assert fig is not None

        # Gauge chart
        fig2 = go.Figure(go.Indicator(
            mode="gauge+number",
            value=75,
            gauge={"axis": {"range": [0, 100]}},
        ))
        assert fig2 is not None
        print("\n📈 Plotly charts created successfully")


# ─── Run Tests ────────────────────────────────────────

if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short", "-s"])
