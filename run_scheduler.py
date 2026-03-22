"""
CLI Runner — Start the Scheduler + Automation System
Usage: python run_scheduler.py [--dry-run] [--scrape-now] [--apply-now]
"""

import sys
import os
import time
import argparse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from loguru import logger


def main():
    parser = argparse.ArgumentParser(description="AI Job Automation Scheduler")
    parser.add_argument("--dry-run", action="store_true", help="Simulate applications")
    parser.add_argument("--scrape-now", action="store_true", help="Run scraper immediately")
    parser.add_argument("--apply-now", action="store_true", help="Run auto-apply immediately")
    parser.add_argument("--summary-now", action="store_true", help="Send daily summary now")
    parser.add_argument("--scrape-hour", type=int, default=9, help="Scrape time (24h)")
    parser.add_argument("--apply-hour", type=int, default=10, help="Apply time (24h)")
    parser.add_argument("--max-applies", type=int, default=10, help="Max applications/day")
    parser.add_argument("--keywords", nargs="+", default=["Machine Learning Engineer"])
    parser.add_argument("--platforms", nargs="+", default=["naukri", "indeed"])
    args = parser.parse_args()

    logger.info(
        f"\n{'═'*60}\n"
        f"🤖 AI JOB AUTOMATION SYSTEM\n"
        f"{'═'*60}\n"
        f"  Keywords:    {', '.join(args.keywords)}\n"
        f"  Platforms:   {', '.join(args.platforms)}\n"
        f"  Max Applies: {args.max_applies}\n"
        f"  Dry Run:     {args.dry_run}\n"
        f"{'═'*60}"
    )

    from scheduler.job_scheduler import get_scheduler

    scheduler = get_scheduler()

    # Run immediate tasks if requested
    if args.scrape_now:
        logger.info("🕷️ Running immediate scrape...")
        scheduler._task_scrape(args.keywords, args.platforms)

    if args.apply_now:
        logger.info("📨 Running immediate auto-apply...")
        scheduler._task_auto_apply(args.max_applies, args.dry_run)

    if args.summary_now:
        logger.info("📊 Sending daily summary...")
        scheduler._task_daily_summary()

    # If no immediate tasks, start the scheduler
    if not (args.scrape_now or args.apply_now or args.summary_now):
        scheduler.setup_default_schedule(
            scrape_hour=args.scrape_hour,
            apply_hour=args.apply_hour,
            scrape_keywords=args.keywords,
            scrape_platforms=args.platforms,
            max_applies=args.max_applies,
            dry_run=args.dry_run,
        )

        scheduler.start()
        logger.info("⏰ Scheduler running. Press Ctrl+C to stop.")

        try:
            while True:
                time.sleep(60)
        except KeyboardInterrupt:
            scheduler.stop()
            logger.info("👋 Goodbye!")


if __name__ == "__main__":
    main()
