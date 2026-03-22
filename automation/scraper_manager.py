"""
Scraper Manager — Multi-Platform Job Scraper Orchestrator
Coordinates scrapers across Naukri, LinkedIn, and Indeed.
Deduplicates results and saves to database with AI analysis.
"""

import time
from datetime import datetime
from typing import Any
from loguru import logger

from config.settings import settings
from database.connection import SessionLocal
from database.crud import save_job, save_jobs_batch, get_job_stats
from database.models import JobStatus


class ScraperManager:
    """
    Orchestrates job scraping across multiple platforms.

    Features:
    - Multi-platform scraping (Naukri, LinkedIn, Indeed)
    - Automatic deduplication
    - AI-powered JD analysis (skill extraction + matching)
    - Database persistence
    - Rate limiting & error handling
    """

    SUPPORTED_PLATFORMS = ["naukri", "linkedin", "indeed"]

    def __init__(self):
        self.results: list[dict] = []
        self.stats = {
            "total_scraped": 0,
            "duplicates_skipped": 0,
            "saved_to_db": 0,
            "errors": 0,
            "platforms_used": [],
        }

    def scrape_all(
        self,
        keyword: str,
        location: str = "",
        platforms: list[str] | None = None,
        max_pages: int = 3,
        headless: bool = True,
        fetch_details: bool = False,
        max_details_per_platform: int = 10,
        analyze_with_ai: bool = True,
        save_to_db: bool = True,
    ) -> dict[str, Any]:
        """
        Scrape jobs from multiple platforms.

        Args:
            keyword: Search keyword (e.g., "AI Engineer")
            location: Location (e.g., "Bangalore")
            platforms: List of platforms to scrape (default: all)
            max_pages: Pages per platform
            headless: Browser headless mode
            fetch_details: Get full JD for each job
            max_details_per_platform: Max detailed JDs per platform
            analyze_with_ai: Parse JDs with AI engine
            save_to_db: Save results to database

        Returns:
            {
                "jobs": list of job dicts,
                "stats": scraping statistics,
                "duration": time taken
            }
        """
        start_time = time.time()
        platforms = platforms or self.SUPPORTED_PLATFORMS
        all_jobs = []

        logger.info(
            f"🚀 Starting multi-platform scrape\n"
            f"   Keyword: {keyword}\n"
            f"   Location: {location or 'Any'}\n"
            f"   Platforms: {', '.join(platforms)}\n"
            f"   Max pages/platform: {max_pages}"
        )

        # ─── Scrape Each Platform ─────────────────────────

        for platform in platforms:
            platform = platform.lower().strip()

            if platform not in self.SUPPORTED_PLATFORMS:
                logger.warning(f"⚠️ Unknown platform: {platform}")
                continue

            try:
                logger.info(f"\n{'='*50}")
                logger.info(f"🌐 Scraping: {platform.upper()}")
                logger.info(f"{'='*50}")

                jobs = self._scrape_platform(
                    platform=platform,
                    keyword=keyword,
                    location=location,
                    max_pages=max_pages,
                    headless=headless,
                    fetch_details=fetch_details,
                    max_details=max_details_per_platform,
                )

                all_jobs.extend(jobs)
                self.stats["platforms_used"].append(platform)
                logger.info(f"✅ {platform}: {len(jobs)} jobs scraped")

                # Delay between platforms
                if platform != platforms[-1]:
                    logger.info("⏳ Waiting before next platform...")
                    time.sleep(5)

            except Exception as e:
                logger.error(f"❌ {platform} scrape failed: {e}")
                self.stats["errors"] += 1

        self.stats["total_scraped"] = len(all_jobs)

        # ─── Deduplicate ─────────────────────────────────

        unique_jobs = self._deduplicate(all_jobs)
        self.stats["duplicates_skipped"] = len(all_jobs) - len(unique_jobs)

        logger.info(
            f"\n📊 Deduplication: {len(all_jobs)} → {len(unique_jobs)} "
            f"({self.stats['duplicates_skipped']} duplicates removed)"
        )

        # ─── AI Analysis ─────────────────────────────────

        if analyze_with_ai and unique_jobs:
            unique_jobs = self._analyze_jobs(unique_jobs)

        # ─── Save to Database ─────────────────────────────

        if save_to_db and unique_jobs:
            saved = self._save_to_database(unique_jobs)
            self.stats["saved_to_db"] = saved

        # ─── Final Report ────────────────────────────────

        duration = time.time() - start_time
        self.results = unique_jobs

        result = {
            "jobs": unique_jobs,
            "stats": self.stats,
            "duration": round(duration, 1),
        }

        logger.info(
            f"\n{'='*50}\n"
            f"🏁 SCRAPING COMPLETE\n"
            f"   Jobs scraped: {self.stats['total_scraped']}\n"
            f"   Unique jobs:  {len(unique_jobs)}\n"
            f"   Saved to DB:  {self.stats['saved_to_db']}\n"
            f"   Errors:       {self.stats['errors']}\n"
            f"   Duration:     {result['duration']}s\n"
            f"{'='*50}"
        )

        return result

    def _scrape_platform(
        self,
        platform: str,
        keyword: str,
        location: str,
        max_pages: int,
        headless: bool,
        fetch_details: bool,
        max_details: int,
    ) -> list[dict]:
        """Route to the appropriate scraper."""

        if platform == "naukri":
            from automation.naukri_bot import NaukriBot
            with NaukriBot(headless=headless) as bot:
                return bot.scrape(
                    keyword=keyword,
                    location=location,
                    max_pages=max_pages,
                    fetch_details=fetch_details,
                    max_details=max_details,
                )

        elif platform == "linkedin":
            from automation.linkedin_bot import LinkedInBot
            with LinkedInBot(headless=headless) as bot:
                return bot.scrape(
                    keyword=keyword,
                    location=location,
                    max_pages=max_pages,
                    fetch_details=fetch_details,
                    max_details=max_details,
                )

        elif platform == "indeed":
            from automation.indeed_bot import IndeedBot
            bot = IndeedBot()
            return bot.scrape(
                keyword=keyword,
                location=location,
                max_pages=max_pages,
                fetch_details=fetch_details,
                max_details=max_details,
            )

        return []

    def _deduplicate(self, jobs: list[dict]) -> list[dict]:
        """Remove duplicate jobs based on URL and title+company."""
        seen_urls = set()
        seen_titles = set()
        unique = []

        for job in jobs:
            url = job.get("url", "")
            title_key = f"{job.get('title', '').lower()}|{job.get('company', '').lower()}"

            # Skip if same URL or same title+company
            if url in seen_urls or title_key in seen_titles:
                continue

            if url:
                seen_urls.add(url)
            seen_titles.add(title_key)
            unique.append(job)

        return unique

    def _analyze_jobs(self, jobs: list[dict]) -> list[dict]:
        """Run AI analysis on scraped jobs (JD parsing + skill matching)."""
        try:
            from ai_engine.jd_parser import parse_jd
            from ai_engine.skill_matcher import match_skills
            from config.profile_loader import load_profile

            profile = load_profile()
            user_skills = profile.all_skills_flat

            logger.info(f"🧠 Analyzing {len(jobs)} jobs with AI engine...")

            for i, job in enumerate(jobs):
                jd_text = job.get("full_description", "") or job.get("description_short", "")

                if jd_text:
                    # Parse JD
                    parsed = parse_jd(jd_text)
                    job["parsed_skills"] = parsed.get("skills", [])
                    job["parsed_experience"] = parsed.get("experience", {})
                    job["parsed_domain"] = parsed.get("domain", "general")
                    job["parsed_keywords"] = parsed.get("keywords", [])

                    # Match skills
                    jd_skills = parsed.get("skills", []) + job.get("skills_found", [])
                    if jd_skills:
                        match_result = match_skills(user_skills, jd_skills)
                        job["match_score"] = match_result["score"]
                        job["matched_skills"] = match_result.get("matched_skills", [])
                        job["missing_skills"] = match_result.get("missing", [])
                    else:
                        job["match_score"] = 0.0
                else:
                    job["match_score"] = 0.0

                if (i + 1) % 10 == 0:
                    logger.info(f"  Analyzed {i + 1}/{len(jobs)}...")

            # Sort by match score (highest first)
            jobs.sort(key=lambda j: j.get("match_score", 0), reverse=True)

            logger.info(
                f"✅ AI analysis complete. "
                f"Top match: {jobs[0].get('match_score', 0):.1f}% "
                f"({jobs[0].get('title', 'N/A')[:40]})"
            )

        except Exception as e:
            logger.warning(f"⚠️ AI analysis failed: {e}")

        return jobs

    def _save_to_database(self, jobs: list[dict]) -> int:
        """Save unique jobs to database."""
        saved = 0
        session = SessionLocal()

        try:
            for job in jobs:
                try:
                    result = save_job(
                        session=session,
                        title=job.get("title", ""),
                        company=job.get("company", "Unknown"),
                        url=job.get("url", ""),
                        location=job.get("location", ""),
                        description=job.get("full_description", "") or job.get("description_short", ""),
                        salary=job.get("salary", ""),
                        skills_required=", ".join(
                            job.get("parsed_skills", []) or job.get("skills_found", [])
                        ),
                        experience_required=job.get("experience", ""),
                        match_score=job.get("match_score", 0.0),
                        source=job.get("source", "unknown"),
                        status=JobStatus.NEW,
                    )
                    if result:
                        saved += 1
                except Exception as e:
                    logger.debug(f"DB save error: {e}")

            session.commit()
        except Exception as e:
            session.rollback()
            logger.error(f"Database save error: {e}")
        finally:
            session.close()

        logger.info(f"💾 Saved {saved}/{len(jobs)} jobs to database")
        return saved

    # ─── Quick Stats ─────────────────────────────────

    def get_top_jobs(self, n: int = 10) -> list[dict]:
        """Get top N jobs sorted by match score."""
        return sorted(
            self.results,
            key=lambda j: j.get("match_score", 0),
            reverse=True,
        )[:n]

    def print_summary(self):
        """Print a rich summary of results."""
        try:
            from rich.console import Console
            from rich.table import Table

            console = Console()

            table = Table(
                title="🎯 Top Job Matches",
                show_header=True,
                header_style="bold cyan",
            )
            table.add_column("#", width=3)
            table.add_column("Title", width=35)
            table.add_column("Company", width=20)
            table.add_column("Match", width=8, justify="center")
            table.add_column("Source", width=10)

            for i, job in enumerate(self.get_top_jobs(15), 1):
                score = job.get("match_score", 0)
                if score >= 70:
                    score_str = f"[green]{score:.0f}%[/green]"
                elif score >= 40:
                    score_str = f"[yellow]{score:.0f}%[/yellow]"
                else:
                    score_str = f"[red]{score:.0f}%[/red]"

                table.add_row(
                    str(i),
                    job.get("title", "")[:35],
                    job.get("company", "")[:20],
                    score_str,
                    job.get("source", ""),
                )

            console.print(table)

        except Exception as e:
            # Fallback plain text
            logger.info("\n🎯 Top Job Matches:")
            for i, job in enumerate(self.get_top_jobs(10), 1):
                logger.info(
                    f"  {i}. {job.get('title', '')[:40]} | "
                    f"{job.get('company', '')[:20]} | "
                    f"Match: {job.get('match_score', 0):.0f}%"
                )


# ─── Quick-Use Function ─────────────────────────────

def scrape_jobs(
    keyword: str,
    location: str = "",
    platforms: list[str] | None = None,
    max_pages: int = 3,
    headless: bool = True,
) -> dict:
    """
    Quick function to scrape and analyze jobs.

    Example:
        result = scrape_jobs(
            "Machine Learning Engineer",
            location="Bangalore",
            platforms=["naukri", "indeed"],
        )
        print(f"Found {len(result['jobs'])} jobs")
    """
    manager = ScraperManager()
    return manager.scrape_all(
        keyword=keyword,
        location=location,
        platforms=platforms,
        max_pages=max_pages,
        headless=headless,
    )
