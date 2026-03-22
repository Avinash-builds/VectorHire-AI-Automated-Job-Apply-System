"""
Apply Manager — Automated Job Application Orchestrator
Coordinates the entire apply pipeline: filter → generate resume → apply → track.
Includes safety limits, database tracking, and notification support.
"""

import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from loguru import logger

from config.settings import settings
from config.profile_loader import load_profile
from database.connection import SessionLocal
from database.crud import save_application, update_application_status, get_daily_stats
from database.models import ApplicationStatus, JobStatus


class ApplyManager:
    """
    Orchestrates the automated job application pipeline.

    Safety Features:
    - Daily application limit (configurable)
    - Minimum match score threshold
    - Cooldown between applications
    - Error tracking per application
    - Database persistence for all attempts
    """

    def __init__(self):
        self.daily_limit = settings.auto_apply.daily_limit
        self.min_score = settings.auto_apply.min_match_score
        self.cooldown = settings.auto_apply.cooldown_seconds
        self.profile = load_profile()
        self.results: list[dict] = []
        self.stats = {
            "total_attempted": 0,
            "successful": 0,
            "failed": 0,
            "skipped": 0,
            "external": 0,
            "already_applied": 0,
        }

    # ─── Main Pipeline ───────────────────────────────

    def run(
        self,
        jobs: list[dict],
        resume_path: str | Path = "",
        generate_resume: bool = False,
        generate_cover_letter: bool = False,
        platform: str = "naukri",
        headless: bool = False,
        dry_run: bool = False,
    ) -> dict[str, Any]:
        """
        Run the full apply pipeline.

        Args:
            jobs: List of job dicts from scraper
            resume_path: Default resume path (overridden if generate_resume=True)
            generate_resume: Generate tailored resume per job
            generate_cover_letter: Generate cover letter per job
            platform: Target platform
            headless: Browser mode
            dry_run: If True, simulate without actually applying

        Returns:
            {
                "results": list of apply result dicts,
                "stats": summary statistics,
                "duration": seconds taken
            }
        """
        start_time = time.time()

        # Check daily limit
        applied_today = self._get_today_count()
        remaining = max(0, self.daily_limit - applied_today)

        if remaining == 0:
            logger.warning(
                f"🛑 Daily limit reached ({self.daily_limit} applications). "
                f"Try again tomorrow!"
            )
            return {"results": [], "stats": self.stats, "duration": 0}

        logger.info(
            f"\n{'='*60}\n"
            f"🚀 AUTO-APPLY PIPELINE\n"
            f"{'='*60}\n"
            f"  Platform:         {platform}\n"
            f"  Jobs to process:  {len(jobs)}\n"
            f"  Daily limit:      {self.daily_limit}\n"
            f"  Applied today:    {applied_today}\n"
            f"  Remaining:        {remaining}\n"
            f"  Min match score:  {self.min_score}%\n"
            f"  Generate resume:  {generate_resume}\n"
            f"  Dry run:          {dry_run}\n"
            f"{'='*60}"
        )

        # Step 1: Filter jobs by match score and status
        eligible = self._filter_jobs(jobs)

        if not eligible:
            logger.warning("⚠️ No eligible jobs found (check match scores)")
            return {"results": [], "stats": self.stats, "duration": 0}

        # Cap at remaining daily limit
        batch = eligible[:remaining]

        logger.info(f"📋 Processing {len(batch)} jobs (from {len(eligible)} eligible)")

        if dry_run:
            return self._dry_run(batch)

        # Step 2: Apply to each job
        if platform == "naukri":
            self._apply_via_naukri(batch, resume_path, generate_resume, generate_cover_letter, headless)
        else:
            logger.warning(f"⚠️ Auto-apply not yet implemented for: {platform}")

        # Step 3: Summary
        duration = time.time() - start_time

        result = {
            "results": self.results,
            "stats": self.stats,
            "duration": round(duration, 1),
        }

        self._print_summary(result)
        return result

    # ─── Job Filtering ───────────────────────────────

    def _filter_jobs(self, jobs: list[dict]) -> list[dict]:
        """Filter and sort jobs for application."""
        eligible = []

        for job in jobs:
            # Skip if already applied
            if job.get("status") == JobStatus.APPLIED.value:
                self.stats["already_applied"] += 1
                continue

            # Skip if below minimum match score
            score = job.get("match_score", 0)
            if score < self.min_score:
                self.stats["skipped"] += 1
                continue

            # Skip if no URL
            if not job.get("url"):
                self.stats["skipped"] += 1
                continue

            eligible.append(job)

        # Sort by match score (highest first)
        eligible.sort(key=lambda j: j.get("match_score", 0), reverse=True)

        logger.info(
            f"🔍 Filter results: {len(eligible)} eligible, "
            f"{self.stats['skipped']} skipped, "
            f"{self.stats['already_applied']} already applied"
        )

        return eligible

    # ─── Naukri Apply Flow ───────────────────────────

    def _apply_via_naukri(
        self,
        jobs: list[dict],
        resume_path: str | Path,
        generate_resume: bool,
        generate_cover_letter: bool,
        headless: bool,
    ):
        """Apply to jobs via Naukri."""
        from automation.naukri_apply import NaukriApplyBot

        with NaukriApplyBot(headless=headless) as bot:
            # Login first
            if not bot.naukri_login():
                logger.error("❌ Naukri login failed — aborting")
                self.stats["failed"] = len(jobs)
                return

            for i, job in enumerate(jobs):
                self.stats["total_attempted"] += 1

                logger.info(
                    f"\n{'─'*50}\n"
                    f"[{i + 1}/{len(jobs)}] {job.get('title', 'N/A')[:40]}\n"
                    f"  Company:  {job.get('company', 'N/A')}\n"
                    f"  Match:    {job.get('match_score', 0):.0f}%\n"
                    f"{'─'*50}"
                )

                # Generate tailored resume if requested
                current_resume = str(resume_path)
                cover_letter_text = ""

                if generate_resume:
                    try:
                        current_resume = self._generate_tailored_resume(job)
                    except Exception as e:
                        logger.warning(f"Resume generation failed, using default: {e}")

                if generate_cover_letter:
                    try:
                        cover_letter_text = self._generate_cover_letter(job)
                    except Exception as e:
                        logger.warning(f"Cover letter generation failed: {e}")

                # Apply
                result = bot.apply_to_job(
                    job_url=job.get("url", ""),
                    resume_path=current_resume,
                    cover_letter=cover_letter_text,
                    job_title=job.get("title", ""),
                    company=job.get("company", ""),
                )

                # Track in database
                self._track_application(job, result, current_resume)

                # Update stats
                if result["success"]:
                    self.stats["successful"] += 1
                elif result.get("method") == "external":
                    self.stats["external"] += 1
                else:
                    self.stats["failed"] += 1

                self.results.append(result)

                # Cooldown between applications
                if i < len(jobs) - 1:
                    logger.debug(f"⏳ Cooling down {self.cooldown}s...")
                    time.sleep(self.cooldown)

    # ─── Resume & Cover Letter Generation ────────────

    def _generate_tailored_resume(self, job: dict) -> str:
        """Generate a tailored resume for this specific job."""
        from ai_engine.resume_generator import get_generator

        generator = get_generator()
        result = generator.generate(
            profile=self.profile,
            jd_skills=job.get("parsed_skills", []) or job.get("skills_found", []),
            jd_keywords=job.get("parsed_keywords", []),
            job_title=job.get("title", ""),
            company=job.get("company", ""),
            job_id=job.get("id"),
            use_llm=False,  # Use template mode for speed
        )

        logger.info(
            f"📝 Resume generated: ATS={result['ats_score']}%, "
            f"Match={result['match_score']}%"
        )
        return result["file_path"]

    def _generate_cover_letter(self, job: dict) -> str:
        """Generate a cover letter for this job."""
        from ai_engine.cover_letter import get_cover_letter_generator

        generator = get_cover_letter_generator()
        result = generator.generate(
            profile=self.profile,
            job_title=job.get("title", ""),
            company=job.get("company", ""),
            jd_skills=job.get("parsed_skills", []),
            matched_skills=job.get("matched_skills", []),
            use_llm=False,
        )

        return result["content"]

    # ─── Database Tracking ───────────────────────────

    def _track_application(self, job: dict, result: dict, resume_path: str):
        """Save application result to database."""
        session = SessionLocal()
        try:
            job_id = job.get("id")
            if not job_id:
                return

            status = (
                ApplicationStatus.APPLIED if result["success"]
                else ApplicationStatus.PENDING
            )

            save_application(
                session,
                {
                    "job_id": job_id,
                    "resume_path": resume_path,
                    "match_score": job.get("match_score", 0),
                    "status": status,
                    "notes": f"Method: {result.get('method', 'unknown')}",
                },
            )

            # Update job status
            from database.crud import update_job_status
            if result["success"]:
                update_job_status(session, job_id, JobStatus.APPLIED)

            session.commit()
        except Exception as e:
            session.rollback()
            logger.debug(f"DB tracking error: {e}")
        finally:
            session.close()

    def _get_today_count(self) -> int:
        """Get number of applications sent today."""
        session = SessionLocal()
        try:
            today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
            stats = get_daily_stats(session, today)
            return stats.applications_sent if stats else 0
        except Exception:
            return 0
        finally:
            session.close()

    # ─── Dry Run ─────────────────────────────────────

    def _dry_run(self, jobs: list[dict]) -> dict[str, Any]:
        """Simulate apply pipeline without actually applying."""
        logger.info("\n🔍 DRY RUN — No actual applications will be sent\n")

        for i, job in enumerate(jobs, 1):
            logger.info(
                f"  [{i}] Would apply to: {job.get('title', 'N/A')[:40]}\n"
                f"      Company: {job.get('company', 'N/A')}\n"
                f"      Match:   {job.get('match_score', 0):.0f}%\n"
                f"      URL:     {job.get('url', 'N/A')[:60]}"
            )

        return {
            "results": [],
            "stats": {"dry_run": True, "would_apply_to": len(jobs)},
            "duration": 0,
        }

    # ─── Summary ─────────────────────────────────────

    def _print_summary(self, result: dict):
        """Print a rich summary of the apply session."""
        try:
            from rich.console import Console
            from rich.table import Table
            from rich.panel import Panel

            console = Console()

            # Stats panel
            stats = self.stats
            panel_text = (
                f"✅ Successful: [green]{stats['successful']}[/green]\n"
                f"❌ Failed:     [red]{stats['failed']}[/red]\n"
                f"🔗 External:   {stats['external']}\n"
                f"⏭️  Skipped:    {stats['skipped']}\n"
                f"⏱️  Duration:   {result['duration']}s"
            )
            console.print(Panel(panel_text, title="📊 Apply Session Results", border_style="cyan"))

            # Results table
            if self.results:
                table = Table(title="Application Details", show_header=True, header_style="bold")
                table.add_column("#", width=3)
                table.add_column("Title", width=30)
                table.add_column("Company", width=15)
                table.add_column("Status", width=10)
                table.add_column("Method", width=12)

                for i, r in enumerate(self.results, 1):
                    status = "[green]✅ Applied[/green]" if r["success"] else "[red]❌ Failed[/red]"
                    table.add_row(
                        str(i),
                        r.get("job_title", "")[:30],
                        r.get("company", "")[:15],
                        status,
                        r.get("method", ""),
                    )

                console.print(table)

        except Exception:
            logger.info(f"\n📊 Results: {self.stats}")


# ─── Convenience Function ────────────────────────────

def auto_apply(
    jobs: list[dict],
    resume_path: str = "",
    platform: str = "naukri",
    max_applies: int | None = None,
    headless: bool = False,
    dry_run: bool = False,
    generate_resume: bool = False,
) -> dict:
    """
    Quick-use auto-apply function.

    Example:
        from automation.apply_manager import auto_apply

        result = auto_apply(
            jobs=scraped_jobs,
            resume_path="path/to/resume.pdf",
            max_applies=5,
            dry_run=True,  # Test first!
        )
    """
    manager = ApplyManager()

    if max_applies:
        manager.daily_limit = max_applies

    return manager.run(
        jobs=jobs,
        resume_path=resume_path,
        generate_resume=generate_resume,
        platform=platform,
        headless=headless,
        dry_run=dry_run,
    )
