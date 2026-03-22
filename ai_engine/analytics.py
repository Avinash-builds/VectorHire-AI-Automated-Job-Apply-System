"""
Application Analytics — Advanced Insights & Reports
Provides analytics on job search performance, skill demand trends,
and application success patterns.
"""

from datetime import datetime, timedelta, timezone
from loguru import logger
from sqlalchemy.orm import Session
from sqlalchemy import func, text

from database.models import Job, Application, ApplicationStatus, JobStatus, Platform


class ApplicationAnalytics:
    """
    Generate analytics and insights from job search data.

    Reports:
    - Skill demand analysis
    - Platform performance comparison
    - Application success rates
    - Match score distribution
    - Weekly progress trends
    """

    def skill_demand_report(self, db: Session) -> dict:
        """
        Analyze which skills are most in-demand across scraped jobs.

        Returns:
            {
                "top_skills": list of (skill, count) tuples,
                "matched_rate": dict of skill -> match %,
                "trending": list of emerging skills,
                "gap_skills": list of frequently missing skills,
            }
        """
        jobs = db.query(Job).filter(Job.required_skills.isnot(None)).all()

        skill_counts: dict[str, int] = {}
        matched_counts: dict[str, int] = {}

        for job in jobs:
            skills = job.required_skills or []
            matched = job.matched_skills or []

            for skill in skills:
                s = skill.lower().strip()
                skill_counts[s] = skill_counts.get(s, 0) + 1

            for skill in matched:
                s = skill.lower().strip()
                matched_counts[s] = matched_counts.get(s, 0) + 1

        # Sort by frequency
        top_skills = sorted(skill_counts.items(), key=lambda x: x[1], reverse=True)[:20]

        # Match rate per skill
        matched_rate = {}
        for skill, count in top_skills:
            matched = matched_counts.get(skill, 0)
            matched_rate[skill] = round((matched / count) * 100, 1) if count > 0 else 0

        # Gap skills — high demand, low match
        gap_skills = [
            skill for skill, count in top_skills
            if matched_rate.get(skill, 0) < 30 and count >= 3
        ]

        return {
            "top_skills": top_skills,
            "matched_rate": matched_rate,
            "gap_skills": gap_skills[:10],
            "total_jobs_analyzed": len(jobs),
        }

    def platform_performance(self, db: Session) -> dict:
        """
        Compare performance across job platforms.

        Returns per platform:
            - Total jobs scraped
            - Average match score
            - Application success rate
        """
        platforms_data = {}

        for platform in Platform:
            jobs = db.query(Job).filter(Job.platform == platform).all()
            if not jobs:
                continue

            total = len(jobs)
            avg_score = sum(j.match_score for j in jobs) / total if total > 0 else 0
            high_match = sum(1 for j in jobs if j.match_score >= 70)
            applied = sum(1 for j in jobs if j.status == JobStatus.APPLIED)

            platforms_data[platform.value] = {
                "total_jobs": total,
                "avg_match_score": round(avg_score, 1),
                "high_match_count": high_match,
                "high_match_rate": round((high_match / total) * 100, 1) if total > 0 else 0,
                "applied": applied,
                "apply_rate": round((applied / total) * 100, 1) if total > 0 else 0,
            }

        return {
            "platforms": platforms_data,
            "best_platform": (
                max(platforms_data.items(), key=lambda x: x[1]["avg_match_score"])[0]
                if platforms_data else "none"
            ),
        }

    def application_funnel(self, db: Session) -> dict:
        """
        Generate application funnel analysis.

        Returns stage counts and conversion rates.
        """
        apps = db.query(Application).all()
        total = len(apps)

        if total == 0:
            return {
                "total": 0,
                "stages": {},
                "conversion_rates": {},
                "success_rate": 0.0,
            }

        stages = {}
        for app in apps:
            status = app.status.value if app.status else "pending"
            stages[status] = stages.get(status, 0) + 1

        # Funnel order
        funnel_order = ["pending", "applied", "viewed", "interview", "offer", "accepted"]
        funnel = {}
        for stage in funnel_order:
            funnel[stage] = stages.get(stage, 0)

        # Conversion rates
        conversions = {}
        prev_count = total
        for stage in funnel_order:
            count = funnel.get(stage, 0)
            conversions[stage] = round((count / prev_count) * 100, 1) if prev_count > 0 else 0
            if count > 0:
                prev_count = count

        return {
            "total": total,
            "stages": funnel,
            "conversion_rates": conversions,
            "success_rate": round(
                (stages.get("offer", 0) + stages.get("accepted", 0)) / total * 100, 1
            ) if total > 0 else 0,
        }

    def match_score_distribution(self, db: Session) -> dict:
        """
        Analyze match score distribution across all jobs.
        """
        jobs = db.query(Job).filter(Job.match_score > 0).all()

        if not jobs:
            return {"total": 0, "distribution": {}, "avg": 0, "median": 0}

        scores = [j.match_score for j in jobs]
        scores.sort()

        # Distribution buckets
        buckets = {
            "0-20%": 0, "21-40%": 0, "41-60%": 0,
            "61-80%": 0, "81-100%": 0,
        }

        for s in scores:
            if s <= 20:
                buckets["0-20%"] += 1
            elif s <= 40:
                buckets["21-40%"] += 1
            elif s <= 60:
                buckets["41-60%"] += 1
            elif s <= 80:
                buckets["61-80%"] += 1
            else:
                buckets["81-100%"] += 1

        avg = sum(scores) / len(scores)
        median = scores[len(scores) // 2]

        return {
            "total": len(scores),
            "distribution": buckets,
            "avg": round(avg, 1),
            "median": round(median, 1),
            "min": round(min(scores), 1),
            "max": round(max(scores), 1),
        }

    def weekly_progress(self, db: Session, weeks: int = 4) -> dict:
        """
        Generate weekly progress report.
        """
        now = datetime.now(timezone.utc)
        weekly_data = []

        for w in range(weeks):
            end = now - timedelta(weeks=w)
            start = end - timedelta(weeks=1)

            jobs_count = db.query(Job).filter(
                Job.scraped_at >= start,
                Job.scraped_at < end,
            ).count()

            apps_count = db.query(Application).filter(
                Application.applied_at >= start,
                Application.applied_at < end,
            ).count()

            weekly_data.append({
                "week": f"W-{w}",
                "start": start.strftime("%Y-%m-%d"),
                "end": end.strftime("%Y-%m-%d"),
                "jobs_scraped": jobs_count,
                "applications_sent": apps_count,
            })

        weekly_data.reverse()

        return {
            "weeks": weekly_data,
            "trend": "up" if len(weekly_data) >= 2 and
                     weekly_data[-1]["applications_sent"] > weekly_data[-2]["applications_sent"]
                     else "stable",
        }

    def generate_full_report(self, db: Session) -> dict:
        """Generate a complete analytics report."""
        logger.info("📊 Generating full analytics report...")

        return {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "skill_demand": self.skill_demand_report(db),
            "platform_performance": self.platform_performance(db),
            "application_funnel": self.application_funnel(db),
            "match_distribution": self.match_score_distribution(db),
            "weekly_progress": self.weekly_progress(db),
        }


# ─── Singleton ───────────────────────────────────────

_analytics = None


def get_analytics() -> ApplicationAnalytics:
    """Get singleton analytics instance."""
    global _analytics
    if _analytics is None:
        _analytics = ApplicationAnalytics()
    return _analytics
