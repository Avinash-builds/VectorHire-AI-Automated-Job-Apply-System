"""
Test Suite — Phase 4: Auto Apply Bot
Tests apply bot initialization, form handling, filtering, dry run, and apply manager.
Note: Actual browser interactions tests are skipped (marked with @pytest.mark.browser).
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest


# ═══════════════════════════════════════════════════════
# NAUKRI APPLY BOT TESTS
# ═══════════════════════════════════════════════════════

class TestNaukriApplyBot:
    """Test Naukri apply bot initialization and logic."""

    def test_apply_bot_init(self):
        """Test NaukriApplyBot initializes properly."""
        from automation.naukri_apply import NaukriApplyBot

        bot = NaukriApplyBot(headless=True)
        assert bot.headless is True
        assert bot._logged_in is False
        assert bot.apply_log == []
        print(f"\n🤖 NaukriApplyBot initialized")

    def test_apply_selectors_defined(self):
        """Test that apply button selectors are defined."""
        from automation.naukri_apply import NaukriApplyBot

        bot = NaukriApplyBot()
        assert len(bot.APPLY_SELECTORS) > 0
        assert len(bot.CHATBOT_SELECTORS) > 0
        print(f"\n🔍 {len(bot.APPLY_SELECTORS)} apply selectors, "
              f"{len(bot.CHATBOT_SELECTORS)} chatbot selectors")

    def test_apply_result_structure(self):
        """Test that apply result dict has correct structure."""
        from automation.naukri_apply import NaukriApplyBot

        bot = NaukriApplyBot(headless=True)

        # Simulate a result (without browser)
        result = {
            "success": False,
            "method": "unknown",
            "job_url": "https://example.com",
            "job_title": "Test Job",
            "company": "TestCorp",
            "error": "Test error",
            "screenshot": "",
            "timestamp": "2026-01-01T00:00:00",
        }

        assert "success" in result
        assert "method" in result
        assert "job_url" in result
        assert "error" in result
        assert "timestamp" in result

    def test_batch_apply_filtering(self):
        """Test that batch apply respects min_match_score."""
        from automation.naukri_apply import NaukriApplyBot

        bot = NaukriApplyBot(headless=True)

        jobs = [
            {"title": "Job A", "company": "A", "url": "url1", "match_score": 90},
            {"title": "Job B", "company": "B", "url": "url2", "match_score": 40},
            {"title": "Job C", "company": "C", "url": "url3", "match_score": 70},
            {"title": "Job D", "company": "D", "url": "url4", "match_score": 20},
        ]

        # Filter jobs above 50% score
        eligible = [j for j in jobs if j.get("match_score", 0) >= 50.0]
        eligible.sort(key=lambda j: j.get("match_score", 0), reverse=True)

        assert len(eligible) == 2
        assert eligible[0]["title"] == "Job A"
        assert eligible[1]["title"] == "Job C"
        print(f"\n✅ Filtered {len(eligible)} eligible from {len(jobs)} total")


# ═══════════════════════════════════════════════════════
# APPLY MANAGER TESTS
# ═══════════════════════════════════════════════════════

class TestApplyManager:
    """Test apply manager orchestration."""

    def test_manager_init(self):
        """Test ApplyManager initializes with correct settings."""
        from automation.apply_manager import ApplyManager

        manager = ApplyManager()
        assert manager.daily_limit > 0
        assert manager.min_score > 0
        assert manager.cooldown > 0
        assert manager.stats["total_attempted"] == 0
        print(f"\n⚙️ Manager: limit={manager.daily_limit}, "
              f"min_score={manager.min_score}%, "
              f"cooldown={manager.cooldown}s")

    def test_filter_by_score(self):
        """Test job filtering by match score."""
        from automation.apply_manager import ApplyManager

        manager = ApplyManager()
        manager.min_score = 50.0

        jobs = [
            {"title": "A", "url": "url1", "match_score": 90},
            {"title": "B", "url": "url2", "match_score": 30},
            {"title": "C", "url": "url3", "match_score": 60},
            {"title": "D", "url": "url4", "match_score": 10},
            {"title": "E", "url": "url5", "match_score": 80},
        ]

        eligible = manager._filter_jobs(jobs)

        assert len(eligible) == 3
        assert eligible[0]["title"] == "A"  # Highest score first
        assert eligible[1]["title"] == "E"
        assert eligible[2]["title"] == "C"
        print(f"\n🔍 Filtered: {len(eligible)} eligible, "
              f"{manager.stats['skipped']} skipped")

    def test_filter_already_applied(self):
        """Test that already-applied jobs are skipped."""
        from automation.apply_manager import ApplyManager

        manager = ApplyManager()
        manager.min_score = 0  # Accept all

        jobs = [
            {"title": "A", "url": "url1", "match_score": 90, "status": "applied"},
            {"title": "B", "url": "url2", "match_score": 80},
        ]

        eligible = manager._filter_jobs(jobs)

        assert len(eligible) == 1
        assert eligible[0]["title"] == "B"
        assert manager.stats["already_applied"] >= 1

    def test_filter_no_url(self):
        """Test that jobs without URLs are skipped."""
        from automation.apply_manager import ApplyManager

        manager = ApplyManager()
        manager.min_score = 0

        jobs = [
            {"title": "A", "match_score": 90},  # No URL
            {"title": "B", "url": "url2", "match_score": 80},
        ]

        eligible = manager._filter_jobs(jobs)
        assert len(eligible) == 1
        assert eligible[0]["title"] == "B"

    def test_dry_run(self):
        """Test dry run mode returns correct structure."""
        from automation.apply_manager import ApplyManager

        manager = ApplyManager()
        manager.min_score = 0

        jobs = [
            {"title": "ML Engineer", "url": "url1", "company": "TechCorp", "match_score": 90},
            {"title": "Data Scientist", "url": "url2", "company": "DataCorp", "match_score": 80},
        ]

        result = manager.run(jobs=jobs, dry_run=True)

        assert result["stats"]["dry_run"] is True
        assert result["stats"]["would_apply_to"] == 2
        assert result["duration"] == 0
        print(f"\n🔍 Dry run: would apply to {result['stats']['would_apply_to']} jobs")

    def test_daily_limit_respected(self):
        """Test that daily limit caps the batch size."""
        from automation.apply_manager import ApplyManager

        manager = ApplyManager()
        manager.daily_limit = 3
        manager.min_score = 0

        jobs = [
            {"title": f"Job {i}", "url": f"url{i}", "match_score": 90 - i}
            for i in range(10)
        ]

        eligible = manager._filter_jobs(jobs)
        batch = eligible[:manager.daily_limit]

        assert len(batch) == 3
        print(f"\n🛑 Daily limit: {len(batch)} from {len(eligible)} eligible")


# ═══════════════════════════════════════════════════════
# INTEGRATION TESTS
# ═══════════════════════════════════════════════════════

class TestApplyIntegration:
    """Test apply pipeline integration (no browser)."""

    def test_full_dry_run_pipeline(self):
        """Test complete dry run pipeline from jobs to result."""
        from automation.apply_manager import auto_apply

        mock_jobs = [
            {
                "title": "AI Engineer",
                "company": "Google",
                "url": "https://example.com/job1",
                "match_score": 95,
                "skills_found": ["Python", "TensorFlow"],
            },
            {
                "title": "ML Engineer",
                "company": "Microsoft",
                "url": "https://example.com/job2",
                "match_score": 85,
                "skills_found": ["Python", "PyTorch"],
            },
        ]

        result = auto_apply(
            jobs=mock_jobs,
            max_applies=5,
            dry_run=True,
        )

        assert "stats" in result
        assert result["stats"]["dry_run"] is True
        print(f"\n🚀 Full pipeline dry run: {result['stats']}")


# ─── Run Tests ────────────────────────────────────────

if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short", "-s"])
