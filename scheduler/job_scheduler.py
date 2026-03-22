"""
Job Scheduler — Automated Pipeline Runner
Schedules periodic scraping, applying, and notification tasks.
Uses APScheduler for cron-like scheduling.
"""

import time
from datetime import datetime
from loguru import logger

from config.settings import settings


class JobScheduler:
    """
    Manages scheduled automation tasks.

    Supported Schedules:
    - Morning scrape (daily at configured time)
    - Auto-apply batch (daily after scraping)
    - Daily summary notification (evening)
    - Profile update check (weekly)
    """

    def __init__(self):
        self._scheduler = None
        self.running = False
        self.jobs_registry: dict = {}
        self.history: list[dict] = []

    @property
    def scheduler(self):
        """Lazy-load APScheduler."""
        if self._scheduler is None:
            try:
                from apscheduler.schedulers.background import BackgroundScheduler
                from apscheduler.triggers.cron import CronTrigger
                from apscheduler.triggers.interval import IntervalTrigger

                self._scheduler = BackgroundScheduler(
                    job_defaults={
                        "coalesce": True,
                        "max_instances": 1,
                        "misfire_grace_time": 300,
                    }
                )
            except ImportError:
                logger.error("APScheduler not installed. Run: pip install apscheduler")
        return self._scheduler

    # ─── Schedule Setup ──────────────────────────────

    def setup_default_schedule(
        self,
        scrape_hour: int = 9,
        apply_hour: int = 10,
        summary_hour: int = 20,
        scrape_keywords: list[str] | None = None,
        scrape_platforms: list[str] | None = None,
        max_applies: int = 10,
        dry_run: bool = True,
    ):
        """
        Set up the default daily schedule.

        Args:
            scrape_hour: Hour to run morning scrape (24h format)
            apply_hour: Hour to run auto-apply
            summary_hour: Hour to send daily summary
            scrape_keywords: Keywords to scrape for
            scrape_platforms: Platforms to scrape
            max_applies: Max applications per day
            dry_run: If True, simulate applying
        """
        if not self.scheduler:
            logger.error("Cannot setup schedule — APScheduler not available")
            return

        from apscheduler.triggers.cron import CronTrigger
        from apscheduler.triggers.interval import IntervalTrigger

        keywords = scrape_keywords or ["Machine Learning Engineer", "AI Engineer"]
        platforms = scrape_platforms or ["naukri", "indeed"]

        # 1. Morning Scrape
        self.scheduler.add_job(
            self._task_scrape,
            CronTrigger(hour=scrape_hour, minute=0),
            id="daily_scrape",
            name="Daily Job Scrape",
            kwargs={
                "keywords": keywords,
                "platforms": platforms,
            },
            replace_existing=True,
        )
        self.jobs_registry["daily_scrape"] = {
            "name": "Daily Job Scrape",
            "schedule": f"Daily at {scrape_hour:02d}:00",
            "enabled": True,
        }

        # 2. Auto Apply
        self.scheduler.add_job(
            self._task_auto_apply,
            CronTrigger(hour=apply_hour, minute=0),
            id="daily_apply",
            name="Daily Auto Apply",
            kwargs={
                "max_applies": max_applies,
                "dry_run": dry_run,
            },
            replace_existing=True,
        )
        self.jobs_registry["daily_apply"] = {
            "name": "Daily Auto Apply",
            "schedule": f"Daily at {apply_hour:02d}:00",
            "enabled": True,
        }

        # 3. Evening Summary
        self.scheduler.add_job(
            self._task_daily_summary,
            CronTrigger(hour=summary_hour, minute=0),
            id="daily_summary",
            name="Daily Summary",
            replace_existing=True,
        )
        self.jobs_registry["daily_summary"] = {
            "name": "Daily Summary Report",
            "schedule": f"Daily at {summary_hour:02d}:00",
            "enabled": True,
        }

        # 4. Health Check — Every 6 hours
        self.scheduler.add_job(
            self._task_health_check,
            IntervalTrigger(hours=6),
            id="health_check",
            name="System Health Check",
            replace_existing=True,
        )
        self.jobs_registry["health_check"] = {
            "name": "Health Check",
            "schedule": "Every 6 hours",
            "enabled": True,
        }

        logger.info(
            f"\n{'='*50}\n"
            f"📅 SCHEDULE CONFIGURED\n"
            f"{'='*50}\n"
            f"  🕷️ Scrape:  {scrape_hour:02d}:00 ({', '.join(keywords[:2])})\n"
            f"  📨 Apply:   {apply_hour:02d}:00 (max={max_applies}, dry={dry_run})\n"
            f"  📊 Summary: {summary_hour:02d}:00\n"
            f"  💚 Health:  Every 6h\n"
            f"{'='*50}"
        )

    # ─── Start / Stop ────────────────────────────────

    def start(self):
        """Start the scheduler."""
        if not self.scheduler:
            logger.error("Scheduler not available")
            return

        if self.running:
            logger.warning("Scheduler already running")
            return

        self.scheduler.start()
        self.running = True
        logger.info("🟢 Scheduler started")

        from notifications.telegram_notifier import get_notifier
        get_notifier().send("🟢 <b>Scheduler Started</b>\nAutomation is now running.")

    def stop(self):
        """Stop the scheduler."""
        if self.scheduler and self.running:
            self.scheduler.shutdown(wait=False)
            self.running = False
            logger.info("🔴 Scheduler stopped")

            from notifications.telegram_notifier import get_notifier
            get_notifier().send("🔴 <b>Scheduler Stopped</b>")

    def get_status(self) -> dict:
        """Get scheduler status."""
        next_runs = {}
        if self.scheduler and self.running:
            for job in self.scheduler.get_jobs():
                next_runs[job.id] = {
                    "name": job.name,
                    "next_run": str(job.next_run_time) if job.next_run_time else None,
                }

        return {
            "running": self.running,
            "jobs": self.jobs_registry,
            "next_runs": next_runs,
            "history": self.history[-10:],
        }

    # ─── Task Implementations ────────────────────────

    def _task_scrape(self, keywords: list[str], platforms: list[str]):
        """Background scraping task."""
        task_id = f"scrape_{datetime.now().strftime('%Y%m%d_%H%M')}"
        logger.info(f"⏰ [Scheduled] Starting scrape: {keywords}")

        try:
            from automation.scraper_manager import ScraperManager
            from notifications.telegram_notifier import get_notifier

            notifier = get_notifier()
            notifier.notify_pipeline_start("Scrape", {
                "keywords": ", ".join(keywords),
                "platforms": ", ".join(platforms),
            })

            manager = ScraperManager()
            all_jobs = []

            for keyword in keywords:
                result = manager.scrape_all(
                    keyword=keyword,
                    platforms=platforms,
                    max_pages=3,
                    headless=True,
                )
                all_jobs.extend(result.get("jobs", []))

            # Notify about results
            notifier.notify_scrape_complete({
                "total_scraped": len(all_jobs),
                "saved_to_db": len(all_jobs),
                "duration": 0,
            })

            # Alert on high matches
            notifier.notify_new_matches(
                [{"title": j.get("title"), "company": j.get("company"),
                  "match_score": j.get("match_score", 0), "url": j.get("url")}
                 for j in all_jobs],
                min_score=80.0,
            )

            self._log_task(task_id, "scrape", "success", f"{len(all_jobs)} jobs")

        except Exception as e:
            logger.error(f"Scheduled scrape failed: {e}")
            self._log_task(task_id, "scrape", "failed", str(e))
            from notifications.telegram_notifier import get_notifier
            get_notifier().notify_error(str(e), "Scheduled Scrape")

    def _task_auto_apply(self, max_applies: int = 10, dry_run: bool = True):
        """Background auto-apply task."""
        task_id = f"apply_{datetime.now().strftime('%Y%m%d_%H%M')}"
        logger.info(f"⏰ [Scheduled] Starting auto-apply (max={max_applies}, dry={dry_run})")

        try:
            from automation.apply_manager import ApplyManager
            from database.connection import SessionLocal
            from database.crud import get_pending_jobs
            from notifications.telegram_notifier import get_notifier

            notifier = get_notifier()
            notifier.notify_pipeline_start("Auto Apply", {
                "max_applies": max_applies,
                "dry_run": dry_run,
            })

            # Get pending jobs
            session = SessionLocal()
            try:
                pending = get_pending_jobs(session, min_score=70.0)
                jobs = [
                    {
                        "id": j.id, "title": j.title, "company": j.company,
                        "url": j.url, "match_score": j.match_score,
                    }
                    for j in pending
                ]
            finally:
                session.close()

            if not jobs:
                logger.info("No pending jobs for auto-apply")
                self._log_task(task_id, "apply", "skipped", "No pending jobs")
                return

            manager = ApplyManager()
            manager.daily_limit = max_applies

            result = manager.run(
                jobs=jobs,
                headless=True,
                dry_run=dry_run,
            )

            notifier.notify_apply_summary(
                result.get("stats", {}),
                result.get("duration", 0),
            )

            self._log_task(task_id, "apply", "success",
                          f"{result['stats'].get('successful', 0)} applied")

        except Exception as e:
            logger.error(f"Scheduled apply failed: {e}")
            self._log_task(task_id, "apply", "failed", str(e))
            from notifications.telegram_notifier import get_notifier
            get_notifier().notify_error(str(e), "Scheduled Apply")

    def _task_daily_summary(self):
        """Send daily summary via Telegram."""
        task_id = f"summary_{datetime.now().strftime('%Y%m%d')}"
        logger.info("⏰ [Scheduled] Sending daily summary")

        try:
            from database.connection import SessionLocal
            from database.crud import get_job_stats, get_application_stats
            from notifications.telegram_notifier import get_notifier

            session = SessionLocal()
            try:
                job_stats = get_job_stats(session)
                app_stats = get_application_stats(session)
            finally:
                session.close()

            get_notifier().notify_daily_summary(job_stats, app_stats)
            self._log_task(task_id, "summary", "success", "Sent")

        except Exception as e:
            logger.error(f"Daily summary failed: {e}")
            self._log_task(task_id, "summary", "failed", str(e))

    def _task_health_check(self):
        """Run system health check."""
        logger.debug("💚 Health check running")
        try:
            from sqlalchemy import text
            from database.connection import SessionLocal
            session = SessionLocal()
            session.execute(text("SELECT 1"))
            session.close()
            self._log_task("health", "health", "ok", "Database OK")
        except Exception as e:
            logger.error(f"Health check failed: {e}")
            self._log_task("health", "health", "error", str(e))
            try:
                from notifications.telegram_notifier import get_notifier
                get_notifier().notify_error(str(e), "Health Check")
            except Exception:
                pass

    # ─── Helpers ─────────────────────────────────────

    def _log_task(self, task_id: str, task_type: str, status: str, detail: str):
        """Log task execution."""
        entry = {
            "id": task_id,
            "type": task_type,
            "status": status,
            "detail": detail,
            "timestamp": datetime.now().isoformat(),
        }
        self.history.append(entry)
        # Keep last 100 entries
        if len(self.history) > 100:
            self.history = self.history[-100:]


# ─── Singleton ───────────────────────────────────────

_scheduler = None


def get_scheduler() -> JobScheduler:
    """Get singleton scheduler instance."""
    global _scheduler
    if _scheduler is None:
        _scheduler = JobScheduler()
    return _scheduler
