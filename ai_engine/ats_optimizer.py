"""
ATS Resume Optimizer & Scorer
Analyzes a resume against a job description and provides an ATS score
with actionable improvement suggestions.

✅ Zero API cost — pure algorithmic analysis.
"""

import re
from typing import Any
from loguru import logger


# Strong action verbs that ATS systems and recruiters prefer
ACTION_VERBS = {
    "technical": [
        "developed", "built", "designed", "implemented", "created",
        "engineered", "architected", "automated", "deployed", "optimized",
        "integrated", "configured", "debugged", "refactored", "migrated",
        "scaled", "containerized", "programmed", "coded", "tested",
    ],
    "leadership": [
        "led", "managed", "directed", "supervised", "coordinated",
        "mentored", "trained", "guided", "spearheaded", "initiated",
        "established", "launched", "founded", "orchestrated",
    ],
    "analytical": [
        "analyzed", "evaluated", "assessed", "researched", "investigated",
        "identified", "diagnosed", "measured", "quantified", "benchmarked",
        "forecasted", "predicted", "modeled", "validated",
    ],
    "achievement": [
        "achieved", "delivered", "improved", "increased", "reduced",
        "accelerated", "enhanced", "streamlined", "maximized", "minimized",
        "saved", "generated", "exceeded", "transformed", "revolutionized",
    ],
}

ALL_ACTION_VERBS = set()
for verbs in ACTION_VERBS.values():
    ALL_ACTION_VERBS.update(verbs)

# ATS-safe section headings
REQUIRED_SECTIONS = [
    "summary", "objective", "professional summary",
    "skills", "technical skills",
    "experience", "work experience", "professional experience",
    "education",
    "projects",
]

BONUS_SECTIONS = [
    "certifications", "certificates",
    "publications",
    "achievements", "awards",
    "languages",
]


class ATSOptimizer:
    """
    Analyze and score resume content for ATS compatibility.
    """

    def score(
        self,
        resume_text: str,
        jd_skills: list[str],
        jd_keywords: list[str] | None = None,
    ) -> dict[str, Any]:
        """
        Calculate ATS score and generate suggestions.

        Args:
            resume_text: Full resume text content
            jd_skills: Skills extracted from job description
            jd_keywords: Additional keywords from JD (optional)

        Returns:
            {
                "ats_score": float (0-100),
                "grade": str (A/B/C/D/F),
                "breakdown": {category: {score, max, details}},
                "suggestions": [str],
                "keyword_analysis": {found: [], missing: []},
            }
        """
        if not resume_text or len(resume_text.strip()) < 50:
            return self._empty_result("Resume text is too short")

        resume_lower = resume_text.lower()
        all_keywords = list(set(
            [s.lower() for s in jd_skills] +
            [k.lower() for k in (jd_keywords or [])]
        ))

        # Run all checks
        checks = {
            "keyword_match": self._check_keywords(resume_lower, all_keywords),
            "action_verbs": self._check_action_verbs(resume_lower),
            "sections": self._check_sections(resume_lower),
            "bullet_quality": self._check_bullet_quality(resume_text),
            "length": self._check_length(resume_text),
            "formatting": self._check_formatting(resume_text),
            "metrics": self._check_metrics(resume_text),
        }

        # Calculate weighted score
        weights = {
            "keyword_match": 30,   # Most important for ATS
            "action_verbs": 15,
            "sections": 15,
            "bullet_quality": 10,
            "length": 10,
            "formatting": 10,
            "metrics": 10,
        }

        total_score = 0
        for check_name, check_result in checks.items():
            weight = weights.get(check_name, 10)
            total_score += check_result["score_pct"] * (weight / 100)

        # Grade
        grade = self._score_to_grade(total_score)

        # Collect all suggestions
        suggestions = []
        for check_result in checks.values():
            suggestions.extend(check_result.get("suggestions", []))

        # Priority sort: critical first
        suggestions = sorted(suggestions, key=lambda s: (
            0 if "❌" in s else (1 if "⚠️" in s else 2)
        ))

        result = {
            "ats_score": round(total_score, 1),
            "grade": grade,
            "breakdown": checks,
            "suggestions": suggestions[:10],  # Top 10 suggestions
            "keyword_analysis": checks["keyword_match"].get("details", {}),
        }

        logger.info(f"📊 ATS Score: {result['ats_score']}% (Grade: {grade})")
        return result

    # ─── Individual Checks ────────────────────────────

    def _check_keywords(self, resume: str, keywords: list[str]) -> dict:
        """Check keyword coverage from JD."""
        if not keywords:
            return {"score_pct": 70.0, "suggestions": [], "details": {}}

        found = [kw for kw in keywords if kw in resume]
        missing = [kw for kw in keywords if kw not in resume]

        score = (len(found) / len(keywords)) * 100 if keywords else 0

        suggestions = []
        if missing:
            top_missing = missing[:5]
            suggestions.append(
                f"❌ Missing {len(missing)} JD keywords: {', '.join(top_missing)}"
            )
        if score < 50:
            suggestions.append(
                "❌ Very low keyword match — restructure Skills section with JD terms"
            )

        return {
            "score_pct": min(score, 100),
            "suggestions": suggestions,
            "details": {"found": found, "missing": missing},
        }

    def _check_action_verbs(self, resume: str) -> dict:
        """Check for strong action verbs in bullet points."""
        found_verbs = [v for v in ALL_ACTION_VERBS if v in resume]
        score = min(len(found_verbs) * 10, 100)  # 10 points per verb, cap at 100

        suggestions = []
        if len(found_verbs) < 5:
            suggestions.append(
                "⚠️ Use more action verbs: developed, implemented, optimized, achieved, led"
            )
        if not any(v in resume for v in ACTION_VERBS["achievement"]):
            suggestions.append(
                "⚠️ Add achievement verbs: improved, increased, reduced, delivered"
            )

        return {
            "score_pct": score,
            "suggestions": suggestions,
            "details": {"verbs_found": found_verbs, "count": len(found_verbs)},
        }

    def _check_sections(self, resume: str) -> dict:
        """Check for required resume sections."""
        found_required = [s for s in REQUIRED_SECTIONS if s in resume]
        found_bonus = [s for s in BONUS_SECTIONS if s in resume]

        # Need at least 4 of the required section types
        # (some are synonyms, so we check presence of concepts)
        has_summary = any(s in resume for s in ["summary", "objective", "professional summary"])
        has_skills = any(s in resume for s in ["skills", "technical skills"])
        has_experience = any(s in resume for s in ["experience", "work experience"])
        has_education = "education" in resume
        has_projects = "projects" in resume

        core_count = sum([has_summary, has_skills, has_experience, has_education, has_projects])
        score = min(core_count * 20, 100)

        suggestions = []
        if not has_summary:
            suggestions.append("⚠️ Add a Professional Summary section (top of resume)")
        if not has_skills:
            suggestions.append("❌ Missing Skills section — critical for ATS!")
        if not has_projects:
            suggestions.append("⚠️ Add a Projects section to showcase hands-on work")

        return {
            "score_pct": score,
            "suggestions": suggestions,
            "details": {
                "required": found_required,
                "bonus": found_bonus,
                "core_sections": core_count,
            },
        }

    def _check_bullet_quality(self, resume: str) -> dict:
        """Check bullet point quality (structure, length, specificity)."""
        lines = resume.split("\n")
        bullet_lines = [
            l.strip() for l in lines
            if l.strip().startswith(("-", "•", "●", "▪", "*"))
        ]

        if not bullet_lines:
            return {
                "score_pct": 30,
                "suggestions": ["⚠️ Use bullet points for experience and projects"],
                "details": {"bullet_count": 0},
            }

        good_bullets = 0
        for bullet in bullet_lines:
            clean = bullet.lstrip("-•●▪* ").strip()
            # Good bullet: 30-200 chars, starts with action verb
            first_word = clean.split()[0].lower() if clean.split() else ""
            is_good_length = 30 <= len(clean) <= 200
            starts_with_verb = first_word in ALL_ACTION_VERBS

            if is_good_length and starts_with_verb:
                good_bullets += 1

        quality_ratio = good_bullets / len(bullet_lines) if bullet_lines else 0
        score = quality_ratio * 100

        suggestions = []
        if quality_ratio < 0.5:
            suggestions.append(
                "⚠️ Most bullets should start with action verbs (developed, built, improved)"
            )
        if len(bullet_lines) < 6:
            suggestions.append("⚠️ Add more bullet points (aim for 10-15 across sections)")

        return {
            "score_pct": min(score, 100),
            "suggestions": suggestions,
            "details": {
                "bullet_count": len(bullet_lines),
                "good_bullets": good_bullets,
            },
        }

    def _check_length(self, resume: str) -> dict:
        """Check resume length (word count)."""
        words = len(resume.split())

        if 300 <= words <= 800:
            score = 100
            suggestions = []
        elif 200 <= words < 300:
            score = 70
            suggestions = ["⚠️ Resume is a bit short — add more detail to projects"]
        elif 800 < words <= 1200:
            score = 80
            suggestions = ["💡 Slightly long — consider trimming less relevant details"]
        elif words > 1200:
            score = 50
            suggestions = ["❌ Resume is too long — keep it under 2 pages (800 words)"]
        else:
            score = 40
            suggestions = ["❌ Resume is too short — add experience, projects, and skills"]

        return {
            "score_pct": score,
            "suggestions": suggestions,
            "details": {"word_count": words},
        }

    def _check_formatting(self, resume: str) -> dict:
        """Check for formatting issues that confuse ATS."""
        issues = []

        # Check for tables (ATS can't read tables)
        if "|" in resume and resume.count("|") > 5:
            issues.append("❌ Avoid tables — ATS cannot parse them")

        # Check for excessive special characters
        special_count = len(re.findall(r'[★☆►▶◆◇■□●○]', resume))
        if special_count > 5:
            issues.append("⚠️ Reduce special characters/symbols — use standard bullets")

        # Check for contact info
        has_email = bool(re.search(r'[\w.]+@[\w.]+\.\w+', resume))
        has_phone = bool(re.search(r'[\d\-+() ]{10,}', resume))

        if not has_email:
            issues.append("❌ Missing email address")
        if not has_phone:
            issues.append("⚠️ Missing phone number")

        score = max(100 - (len(issues) * 20), 20)

        return {
            "score_pct": score,
            "suggestions": issues,
            "details": {"issues_count": len(issues)},
        }

    def _check_metrics(self, resume: str) -> dict:
        """Check for quantifiable metrics (numbers, percentages)."""
        # Look for numbers and percentages
        numbers = re.findall(r'\d+[%+]?', resume)
        percentages = [n for n in numbers if '%' in n]

        # Good metrics: "improved by 30%", "processed 10K+", "reduced latency by 40%"
        metric_patterns = [
            r'\d+%', r'\d+\+', r'\d+x',
            r'increased.*\d+', r'reduced.*\d+', r'improved.*\d+',
            r'processed.*\d+', r'achieved.*\d+',
        ]
        metrics_found = sum(
            1 for p in metric_patterns if re.search(p, resume, re.IGNORECASE)
        )

        score = min(metrics_found * 20, 100)

        suggestions = []
        if metrics_found < 3:
            suggestions.append(
                "⚠️ Add quantifiable metrics: 'Improved accuracy by 15%', "
                "'Processed 10K+ records', 'Reduced latency by 40%'"
            )

        return {
            "score_pct": score,
            "suggestions": suggestions,
            "details": {
                "numbers_found": len(numbers),
                "percentages": len(percentages),
                "metric_patterns": metrics_found,
            },
        }

    # ─── Helpers ──────────────────────────────────────

    def _score_to_grade(self, score: float) -> str:
        """Convert numeric score to letter grade."""
        if score >= 90:
            return "A+"
        elif score >= 80:
            return "A"
        elif score >= 70:
            return "B"
        elif score >= 60:
            return "C"
        elif score >= 50:
            return "D"
        return "F"

    def _empty_result(self, reason: str) -> dict:
        return {
            "ats_score": 0,
            "grade": "F",
            "breakdown": {},
            "suggestions": [f"❌ {reason}"],
            "keyword_analysis": {"found": [], "missing": []},
        }


# ─── Module convenience ──────────────────────────────
_optimizer = None


def get_optimizer() -> ATSOptimizer:
    global _optimizer
    if _optimizer is None:
        _optimizer = ATSOptimizer()
    return _optimizer


def score_resume(
    resume_text: str, jd_skills: list[str], jd_keywords: list[str] | None = None
) -> dict[str, Any]:
    """Convenience: score a resume against a JD."""
    return get_optimizer().score(resume_text, jd_skills, jd_keywords)
