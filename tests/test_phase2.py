"""
Test Suite — Phase 2: AI Engine
Tests for JD parser, skill matcher, ATS optimizer, embeddings, and resume generator.
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest


# ═══════════════════════════════════════════════════════
# JD PARSER TESTS
# ═══════════════════════════════════════════════════════

class TestJDParser:
    """Test job description parsing."""

    def test_parse_real_jd(self):
        """Test parsing a realistic job description."""
        from ai_engine.jd_parser import parse_jd

        jd = """
        We are looking for an AI/ML Engineer to join our team.

        Requirements:
        - 2-4 years of experience in Machine Learning
        - Strong Python programming skills
        - Experience with TensorFlow or PyTorch
        - Knowledge of NLP and Computer Vision
        - Familiarity with AWS or GCP cloud services
        - B.Tech or M.Tech in Computer Science

        Responsibilities:
        - Develop and deploy ML models to production
        - Build data pipelines for model training
        - Collaborate with cross-functional teams
        """
        result = parse_jd(jd)

        assert isinstance(result, dict)
        assert len(result["skills"]) > 0
        assert "python" in result["skills"]
        assert result["experience"]["years_min"] is not None
        # Keywords may be empty if KeyBERT/spaCy unavailable (Python 3.14)
        assert isinstance(result["keywords"], list)
        print(f"\n📋 Skills found: {result['skills']}")
        print(f"📋 Experience: {result['experience']}")

    def test_parse_empty_jd(self):
        """Test graceful handling of empty JD."""
        from ai_engine.jd_parser import parse_jd

        result = parse_jd("")
        assert result["skills"] == []
        assert result["raw_length"] == 0

    def test_parse_skills_extraction(self):
        """Test specific skill extraction."""
        from ai_engine.jd_parser import parse_jd

        jd = "Need Python, TensorFlow, AWS experience. Must know SQL and Docker."
        result = parse_jd(jd)

        skills = result["skills"]
        assert "python" in skills
        assert "tensorflow" in skills
        assert "aws" in skills
        assert "sql" in skills
        assert "docker" in skills

    def test_detect_experience_level(self):
        """Test experience level detection."""
        from ai_engine.jd_parser import parse_jd

        jd_senior = "Senior ML Engineer with 5+ years of experience required."
        result = parse_jd(jd_senior)
        assert result["experience"]["level"] == "senior"

        jd_intern = "We are hiring interns for our AI team."
        result = parse_jd(jd_intern)
        assert result["experience"]["level"] == "intern"

    def test_detect_domain(self):
        """Test domain detection."""
        from ai_engine.jd_parser import parse_jd

        jd_ml = "Looking for a machine learning engineer for deep learning projects."
        result = parse_jd(jd_ml)
        assert result["domain"] == "ai_ml"


# ═══════════════════════════════════════════════════════
# SKILL MATCHER TESTS
# ═══════════════════════════════════════════════════════

class TestSkillMatcher:
    """Test semantic skill matching engine."""

    def test_exact_match(self):
        """Test exact skill matching."""
        from ai_engine.skill_matcher import match_skills

        user = ["Python", "TensorFlow", "SQL"]
        jd = ["Python", "TensorFlow", "SQL"]
        result = match_skills(user, jd)

        assert result["score"] == 100.0
        assert len(result["missing"]) == 0
        print(f"\n🎯 Score: {result['score']}%")

    def test_partial_match(self):
        """Test partial skill matching."""
        from ai_engine.skill_matcher import match_skills

        user = ["Python", "TensorFlow"]
        jd = ["Python", "TensorFlow", "AWS", "Docker"]
        result = match_skills(user, jd)

        assert 40 <= result["score"] <= 60  # ~50% match
        assert "aws" in result["missing"]
        assert "docker" in result["missing"]
        print(f"\n🎯 Score: {result['score']}%, Missing: {result['missing']}")

    def test_semantic_match(self):
        """Test that semantic matching catches related skills."""
        from ai_engine.skill_matcher import match_skills

        user = ["CNN", "RNN", "LSTM", "Python"]
        jd = ["Deep Learning", "Python", "Neural Networks"]
        result = match_skills(user, jd)

        # Should match "Deep Learning" via synonym of CNN/RNN
        assert result["score"] > 50
        print(f"\n🎯 Semantic score: {result['score']}%")
        print(f"   Matched: {result['matched_skills']}")
        print(f"   Breakdown: {result['breakdown']}")

    def test_empty_skills(self):
        """Test handling of empty skill lists."""
        from ai_engine.skill_matcher import match_skills

        result = match_skills([], ["Python"])
        assert result["score"] == 0.0

        result = match_skills(["Python"], [])
        assert result["score"] == 0.0

    def test_suggestions_generated(self):
        """Test that suggestions are generated for missing skills."""
        from ai_engine.skill_matcher import match_skills

        user = ["Python"]
        jd = ["Python", "AWS", "Docker", "Kubernetes", "TensorFlow"]
        result = match_skills(user, jd)

        assert len(result["suggestions"]) > 0
        assert len(result["missing"]) > 0
        print(f"\n💡 Suggestions: {result['suggestions']}")


# ═══════════════════════════════════════════════════════
# ATS OPTIMIZER TESTS
# ═══════════════════════════════════════════════════════

class TestATSOptimizer:
    """Test ATS resume scoring."""

    def test_score_good_resume(self):
        """Test scoring a well-crafted resume."""
        from ai_engine.ats_optimizer import score_resume

        resume = """
        John Doe
        john@email.com | +91-9876543210

        Professional Summary
        Experienced AI Engineer with expertise in Python, Machine Learning, and TensorFlow.

        Technical Skills
        Programming: Python, SQL, JavaScript
        AI/ML: Machine Learning, TensorFlow, PyTorch, NLP
        Cloud: AWS, Docker, Kubernetes

        Experience
        AI Engineer | TechCorp | 2023-2025
        - Developed machine learning models achieving 95% accuracy on classification tasks
        - Built automated data pipeline processing 10K+ records daily
        - Reduced model inference latency by 40% through TensorRT optimization
        - Implemented CI/CD pipeline for ML model deployment

        Projects
        Wildlife Detection System
        - Built real-time object detection system using YOLOv8 with 94% mAP
        - Automated alert system processing 30 FPS video streams

        Education
        B.Tech Computer Science | University | 2020-2024
        GPA: 8.5/10

        Certifications
        - Deep Learning Specialization - Coursera
        """

        result = score_resume(
            resume,
            jd_skills=["python", "machine learning", "tensorflow", "aws", "nlp"],
        )

        assert result["ats_score"] > 50
        assert result["grade"] in ["A+", "A", "B", "C"]
        print(f"\n📊 ATS Score: {result['ats_score']}% (Grade: {result['grade']})")
        print(f"   Suggestions: {result['suggestions'][:3]}")

    def test_score_weak_resume(self):
        """Test scoring a weak resume."""
        from ai_engine.ats_optimizer import score_resume

        resume = "Hi I know some coding and want a job."

        result = score_resume(
            resume,
            jd_skills=["python", "machine learning", "tensorflow"],
        )

        assert result["ats_score"] < 50
        assert len(result["suggestions"]) > 0
        print(f"\n📊 Weak resume score: {result['ats_score']}%")

    def test_keyword_analysis(self):
        """Test keyword analysis detail."""
        from ai_engine.ats_optimizer import score_resume

        resume = """
        John Doe | john@email.com | +91-9876543210

        Skills: Python, TensorFlow, Machine Learning, pandas, numpy

        Experience:
        - Built machine learning models with Python and TensorFlow
        - Developed data processing pipelines
        """
        result = score_resume(
            resume,
            jd_skills=["python", "tensorflow", "aws", "docker"],
        )

        kw = result["keyword_analysis"]
        assert "python" in kw["found"]
        assert "tensorflow" in kw["found"]
        assert "aws" in kw["missing"]


# ═══════════════════════════════════════════════════════
# EMBEDDINGS ENGINE TESTS
# ═══════════════════════════════════════════════════════

class TestEmbeddingsEngine:
    """Test vector embeddings and FAISS search."""

    def test_encode_text(self):
        """Test basic text encoding."""
        from ai_engine.embeddings import get_engine

        engine = get_engine()
        vec = engine.encode_single("Machine Learning Engineer")

        assert vec.shape == (384,)
        assert abs(float(vec.dot(vec)) - 1.0) < 0.01  # Normalized
        print(f"\n🔢 Vector shape: {vec.shape}, norm: {float(vec.dot(vec)):.4f}")

    def test_similarity_related(self):
        """Test that related texts have high similarity."""
        from ai_engine.embeddings import get_engine

        engine = get_engine()
        sim = engine.compute_similarity(
            "Deep Learning Neural Networks",
            "CNN RNN LSTM Machine Learning"
        )

        assert sim > 0.4  # Related concepts should be similar
        print(f"\n🔗 Similarity (related): {sim:.4f}")

    def test_similarity_unrelated(self):
        """Test that unrelated texts have low similarity."""
        from ai_engine.embeddings import get_engine

        engine = get_engine()
        sim = engine.compute_similarity(
            "Python Machine Learning TensorFlow",
            "Cooking Italian Pasta Recipe"
        )

        assert sim < 0.3  # Unrelated should be dissimilar
        print(f"\n🔗 Similarity (unrelated): {sim:.4f}")

    def test_faiss_index_operations(self):
        """Test adding to and searching FAISS index."""
        from ai_engine.embeddings import EmbeddingsEngine

        # Create fresh engine (not singleton, to avoid pollution)
        engine = EmbeddingsEngine()
        engine.clear_index()

        # Add some job descriptions
        texts = [
            "Python Machine Learning Engineer with TensorFlow experience",
            "Frontend React Developer with TypeScript skills",
            "Data Scientist with SQL and statistical modeling",
            "DevOps Engineer with Docker and Kubernetes",
        ]
        metadata = [
            {"job_id": 1, "title": "ML Engineer"},
            {"job_id": 2, "title": "Frontend Dev"},
            {"job_id": 3, "title": "Data Scientist"},
            {"job_id": 4, "title": "DevOps Engineer"},
        ]

        added = engine.add_to_index(texts, metadata)
        assert added == 4
        assert engine.total_vectors == 4

        # Search for ML-related query
        results = engine.search("deep learning AI model training", k=2)
        assert len(results) > 0
        # First result should be ML Engineer or Data Scientist
        print(f"\n🔍 Search results for 'deep learning AI': {results}")

        engine.clear_index()


# ═══════════════════════════════════════════════════════
# RESUME GENERATOR TESTS
# ═══════════════════════════════════════════════════════

class TestResumeGenerator:
    """Test resume generation (template mode only, no LLM calls)."""

    def test_generate_resume(self):
        """Test generating a resume in template mode."""
        from ai_engine.resume_generator import get_generator
        from config.profile_loader import load_profile

        generator = get_generator()
        profile = load_profile()

        result = generator.generate(
            profile=profile,
            jd_skills=["python", "machine learning", "tensorflow", "nlp"],
            jd_keywords=["ai", "deep learning", "data science"],
            job_title="AI Engineer",
            company="TechCorp",
            use_llm=False,
        )

        assert result["html"] != ""
        assert result["ats_score"] >= 0
        assert result["match_score"] >= 0
        assert result["file_path"] != ""
        print(f"\n📝 Resume generated:")
        print(f"   ATS Score: {result['ats_score']}%")
        print(f"   Match Score: {result['match_score']}%")
        print(f"   File: {result['file_path']}")


# ─── Run Tests ────────────────────────────────────────

if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short", "-s"])
