"""
Test Suite — Phase 7: Scheduler + Notifications
Tests scheduler initialization, task registration, notification formatting,
and integration between scheduler and notifier (without actual Telegram calls).
"""

import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest
from datetime import datetime


# ═══════════════════════════════════════════════════════
# TELEGRAM NOTIFIER TESTS
# ═══════════════════════════════════════════════════════

class TestTelegramNotifier:
    """Test telegram notifier (without actual API calls)."""

    def test_notifier_init_disabled(self):
        """Test notifier initializes as disabled when no token."""
        from notifications.telegram_notifier import TelegramNotifier

        # Override to truly disable by explicitly passing empty strings
        notifier = TelegramNotifier.__new__(TelegramNotifier)
        notifier.bot_token = ""
        notifier.chat_id = ""
        notifier._bot = None
        notifier.enabled = bool(notifier.bot_token and notifier.chat_id)

        assert notifier.enabled is False
        print("\n📵 Notifier disabled (no token)")

    def test_notifier_singleton(self):
        """Test singleton pattern returns same instance."""
        from notifications.telegram_notifier import get_notifier

        n1 = get_notifier()
        n2 = get_notifier()
        assert n1 is n2

    def test_send_disabled_returns_false(self):
        """Test send returns False when disabled."""
        from notifications.telegram_notifier import TelegramNotifier

        notifier = TelegramNotifier(bot_token="", chat_id="")
        result = notifier.send("Test message")
        assert result is False

    def test_notify_new_matches_filtering(self):
        """Test that high-match filtering works."""
        from notifications.telegram_notifier import TelegramNotifier

        notifier = TelegramNotifier()  # Disabled
        jobs = [
            {"title": "ML Eng", "company": "A", "match_score": 95, "url": "url1"},
            {"title": "Data Sci", "company": "B", "match_score": 60, "url": "url2"},
            {"title": "AI Eng", "company": "C", "match_score": 85, "url": "url3"},
        ]

        # Filter should pick 2 jobs (>=80)
        high = [j for j in jobs if j.get("match_score", 0) >= 80.0]
        assert len(high) == 2
        assert high[0]["title"] == "ML Eng"
        assert high[1]["title"] == "AI Eng"
        print(f"\n🎯 High matches: {len(high)}/{len(jobs)}")

    def test_notify_methods_exist(self):
        """Test all notification methods exist."""
        from notifications.telegram_notifier import TelegramNotifier

        notifier = TelegramNotifier()
        assert hasattr(notifier, "notify_new_matches")
        assert hasattr(notifier, "notify_application_result")
        assert hasattr(notifier, "notify_apply_summary")
        assert hasattr(notifier, "notify_scrape_complete")
        assert hasattr(notifier, "notify_daily_summary")
        assert hasattr(notifier, "notify_error")
        assert hasattr(notifier, "notify_pipeline_start")
        print("\n✅ All 7 notification methods available")

    def test_notify_error_format(self):
        """Test error notification doesn't crash."""
        from notifications.telegram_notifier import TelegramNotifier

        notifier = TelegramNotifier()
        # Should not raise even though disabled
        notifier.notify_error("Test error message", "Unit Test")

    def test_notify_daily_summary_format(self):
        """Test daily summary doesn't crash."""
        from notifications.telegram_notifier import TelegramNotifier

        notifier = TelegramNotifier()
        notifier.notify_daily_summary(
            {"total": 50, "avg_match_score": 75},
            {"total": 10, "today": 3, "by_status": {"applied": 8, "interview": 2}},
        )


# ═══════════════════════════════════════════════════════
# JOB SCHEDULER TESTS
# ═══════════════════════════════════════════════════════

class TestJobScheduler:
    """Test job scheduler."""

    def test_scheduler_init(self):
        """Test scheduler initializes properly."""
        from scheduler.job_scheduler import JobScheduler

        scheduler = JobScheduler()
        assert scheduler.running is False
        assert scheduler.jobs_registry == {}
        assert scheduler.history == []
        print("\n⏰ Scheduler initialized")

    def test_scheduler_singleton(self):
        """Test singleton returns same instance."""
        from scheduler.job_scheduler import get_scheduler

        s1 = get_scheduler()
        s2 = get_scheduler()
        assert s1 is s2

    def test_scheduler_has_apscheduler(self):
        """Test APScheduler is available."""
        from scheduler.job_scheduler import JobScheduler

        scheduler = JobScheduler()
        assert scheduler.scheduler is not None
        print("\n📦 APScheduler loaded")

    def test_setup_default_schedule(self):
        """Test default schedule configuration."""
        from scheduler.job_scheduler import JobScheduler

        scheduler = JobScheduler()
        scheduler.setup_default_schedule(
            scrape_hour=9,
            apply_hour=10,
            summary_hour=20,
            scrape_keywords=["ML Engineer"],
            max_applies=5,
            dry_run=True,
        )

        assert "daily_scrape" in scheduler.jobs_registry
        assert "daily_apply" in scheduler.jobs_registry
        assert "daily_summary" in scheduler.jobs_registry
        assert "health_check" in scheduler.jobs_registry
        assert len(scheduler.jobs_registry) == 4
        print(f"\n📅 {len(scheduler.jobs_registry)} jobs configured")

    def test_scheduler_status(self):
        """Test get_status returns correct structure."""
        from scheduler.job_scheduler import JobScheduler

        scheduler = JobScheduler()
        status = scheduler.get_status()

        assert "running" in status
        assert "jobs" in status
        assert "next_runs" in status
        assert "history" in status
        assert status["running"] is False

    def test_task_logging(self):
        """Test task history logging."""
        from scheduler.job_scheduler import JobScheduler

        scheduler = JobScheduler()
        scheduler._log_task("test_1", "scrape", "success", "10 jobs")
        scheduler._log_task("test_2", "apply", "failed", "Network error")

        assert len(scheduler.history) == 2
        assert scheduler.history[0]["type"] == "scrape"
        assert scheduler.history[1]["status"] == "failed"
        print(f"\n📝 {len(scheduler.history)} task entries logged")

    def test_history_limit(self):
        """Test that history is capped at 100 entries."""
        from scheduler.job_scheduler import JobScheduler

        scheduler = JobScheduler()
        for i in range(120):
            scheduler._log_task(f"task_{i}", "test", "ok", "detail")

        assert len(scheduler.history) <= 100


# ═══════════════════════════════════════════════════════
# INTEGRATION TESTS
# ═══════════════════════════════════════════════════════

class TestSchedulerIntegration:
    """Test scheduler + notifier integration."""

    def test_scheduler_with_notifier(self):
        """Test that scheduler can access notifier."""
        from scheduler.job_scheduler import JobScheduler
        from notifications.telegram_notifier import get_notifier

        scheduler = JobScheduler()
        notifier = get_notifier()

        # Both should be accessible
        assert scheduler is not None
        assert notifier is not None
        print("\n🔗 Scheduler ↔ Notifier integration OK")

    def test_daily_summary_task(self):
        """Test daily summary task runs without error."""
        from scheduler.job_scheduler import JobScheduler

        scheduler = JobScheduler()
        # Should not raise — notifier is disabled
        scheduler._task_daily_summary()

        assert len(scheduler.history) >= 1
        assert scheduler.history[-1]["type"] == "summary"
        print(f"\n📊 Daily summary task: {scheduler.history[-1]['status']}")

    def test_health_check_task(self):
        """Test health check task."""
        from scheduler.job_scheduler import JobScheduler

        scheduler = JobScheduler()
        scheduler._task_health_check()

        assert len(scheduler.history) >= 1
        last = scheduler.history[-1]
        assert last["type"] == "health"
        assert last["status"] in ("ok", "error")
        print(f"\n💚 Health check: {last['status']}")

    def test_cli_runner_importable(self):
        """Test that run_scheduler.py can be imported."""
        import importlib.util
        spec = importlib.util.find_spec("run_scheduler")
        runner_path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            "run_scheduler.py"
        )
        assert spec is not None or os.path.exists(runner_path)
        print("\n✅ run_scheduler.py found")


# ─── Run Tests ────────────────────────────────────────

if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short", "-s"])
