"""
Dynamic ATS Resume Generator
Generates customized, ATS-optimized resumes for each job
using Jinja2 templates + optional LLM enhancement.

Mode 1: Template-only (FREE, no API)
Mode 2: LLM-enhanced (uses Ollama locally or OpenAI)
"""

import json
from pathlib import Path
from datetime import datetime
from typing import Any
from loguru import logger

from jinja2 import Environment, FileSystemLoader, select_autoescape

from config.settings import settings
from config.profile_loader import UserProfile, load_profile
from ai_engine.skill_matcher import match_skills
from ai_engine.ats_optimizer import score_resume


class ResumeGenerator:
    """
    Generate tailored ATS resumes per job listing.
    Reorders skills, selects relevant projects, and injects keywords.
    """

    def __init__(self):
        """Initialize Jinja2 template engine."""
        self.template_dir = settings.templates_dir
        self.output_dir = settings.resumes_dir

        # Ensure template directory exists
        self.template_dir.mkdir(parents=True, exist_ok=True)
        self.output_dir.mkdir(parents=True, exist_ok=True)

        # Create default template if missing
        self._ensure_default_template()

        # Setup Jinja2
        self.env = Environment(
            loader=FileSystemLoader(str(self.template_dir)),
            autoescape=select_autoescape(["html"]),
        )

    def generate(
        self,
        profile: UserProfile,
        jd_skills: list[str],
        jd_keywords: list[str],
        job_title: str = "",
        company: str = "",
        job_id: int | None = None,
        use_llm: bool = False,
    ) -> dict[str, Any]:
        """
        Generate a tailored resume.

        Args:
            profile: User profile data
            jd_skills: Skills extracted from JD
            jd_keywords: Additional keywords from JD
            job_title: Target job title
            company: Target company name
            job_id: Database job ID (for file naming)
            use_llm: Whether to use LLM for summary generation

        Returns:
            {
                "html": str,
                "content": dict,
                "ats_score": float,
                "match_score": float,
                "file_path": str,
                "suggestions": list,
            }
        """
        logger.info(f"📝 Generating resume for: {job_title} @ {company}")

        # Step 1: Match skills to determine order
        match_result = match_skills(profile.all_skills_flat, jd_skills)

        # Step 2: Prepare resume content with smart ordering
        content = self._prepare_content(
            profile=profile,
            match_result=match_result,
            jd_skills=jd_skills,
            jd_keywords=jd_keywords,
            job_title=job_title,
            company=company,
            use_llm=use_llm,
        )

        # Step 3: Render HTML
        html = self._render_html(content)

        # Step 4: Score the resume
        ats_result = score_resume(html, jd_skills, jd_keywords)

        # Step 5: If score < 75, try to auto-improve (up to 2 iterations)
        iterations = 0
        while ats_result["ats_score"] < 75 and iterations < 2:
            logger.info(f"♻️ ATS score {ats_result['ats_score']}% — auto-improving...")
            content = self._auto_improve(content, ats_result, jd_skills, jd_keywords)
            html = self._render_html(content)
            ats_result = score_resume(html, jd_skills, jd_keywords)
            iterations += 1

        # Step 6: Save to file
        file_path = self._save_html(html, job_id, job_title, company)

        result = {
            "html": html,
            "content": content,
            "ats_score": ats_result["ats_score"],
            "ats_grade": ats_result["grade"],
            "match_score": match_result["score"],
            "file_path": str(file_path),
            "suggestions": ats_result["suggestions"],
            "iterations": iterations + 1,
        }

        logger.info(
            f"✅ Resume generated: ATS={result['ats_score']}% "
            f"Match={result['match_score']}% → {file_path.name}"
        )

        return result

    def _prepare_content(
        self,
        profile: UserProfile,
        match_result: dict,
        jd_skills: list[str],
        jd_keywords: list[str],
        job_title: str,
        company: str,
        use_llm: bool,
    ) -> dict[str, Any]:
        """Prepare structured content with smart skill ordering."""

        # Reorder skills: matched skills first, then remaining
        matched_skill_names = set(match_result.get("matched_skills", []))
        all_skills_by_category = {}

        for category, skills in profile.skills.items():
            # Sort: matched skills first within each category
            sorted_skills = sorted(
                skills,
                key=lambda s: (0 if s.lower() in matched_skill_names else 1, s)
            )
            all_skills_by_category[category] = sorted_skills

        # Select most relevant projects
        relevant_projects = self._rank_projects(
            profile.projects, jd_skills, jd_keywords
        )

        # Generate summary
        if use_llm:
            summary = self._generate_llm_summary(
                profile, job_title, company, jd_skills
            )
        else:
            summary = self._generate_template_summary(
                profile, job_title, company, matched_skill_names
            )

        return {
            "name": profile.name,
            "email": profile.email,
            "phone": profile.phone,
            "linkedin": profile.linkedin,
            "github": profile.github,
            "portfolio": profile.portfolio,
            "location": profile.location,
            "summary": summary,
            "skills": all_skills_by_category,
            "skills_flat": profile.all_skills_flat,
            "experience": profile.experience,
            "projects": relevant_projects,
            "education": profile.education,
            "certifications": profile.certifications,
            "target_title": job_title,
            "target_company": company,
            "matched_skills": list(matched_skill_names),
            "missing_skills": match_result.get("missing", []),
            "generated_at": datetime.now().strftime("%Y-%m-%d"),
        }

    def _rank_projects(
        self,
        projects: list[dict],
        jd_skills: list[str],
        jd_keywords: list[str],
    ) -> list[dict]:
        """Rank projects by relevance to JD."""
        jd_terms = set(s.lower() for s in jd_skills + jd_keywords)

        scored_projects = []
        for project in projects:
            project_terms = set(
                [t.lower() for t in project.get("tech", [])] +
                [k.lower() for k in project.get("keywords", [])]
            )
            relevance = len(project_terms & jd_terms)
            scored_projects.append((relevance, project))

        # Sort by relevance (high to low)
        scored_projects.sort(key=lambda x: x[0], reverse=True)

        return [p for _, p in scored_projects]

    def _generate_template_summary(
        self,
        profile: UserProfile,
        job_title: str,
        company: str,
        matched_skills: set[str],
    ) -> str:
        """Generate summary using template (no API cost)."""
        top_skills = list(matched_skills)[:5]
        skills_text = ", ".join(top_skills) if top_skills else "Python, Machine Learning"

        summary = (
            f"Motivated {profile.education[0].get('degree', 'CS')} student "
            f"with hands-on experience in {skills_text}. "
            f"Passionate about building production-grade AI systems with "
            f"strong foundation in software engineering and data science. "
        )

        if job_title:
            summary += f"Seeking a {job_title} role "
            if company:
                summary += f"at {company} "
            summary += "to apply technical expertise and drive impactful results."

        return summary

    def _generate_llm_summary(
        self,
        profile: UserProfile,
        job_title: str,
        company: str,
        jd_skills: list[str],
    ) -> str:
        """Generate summary using LLM (Ollama or OpenAI)."""
        try:
            if settings.llm.use_local_llm:
                return self._ollama_summary(profile, job_title, company, jd_skills)
            else:
                return self._openai_summary(profile, job_title, company, jd_skills)
        except Exception as e:
            logger.warning(f"LLM summary failed, using template: {e}")
            return self._generate_template_summary(
                profile, job_title, company, set(s.lower() for s in jd_skills[:5])
            )

    def _ollama_summary(self, profile, job_title, company, jd_skills) -> str:
        """Generate summary via Ollama (local, free)."""
        try:
            import ollama
            prompt = (
                f"Write a 2-3 sentence professional resume summary for:\n"
                f"Name: {profile.name}\n"
                f"Target Role: {job_title} at {company}\n"
                f"Key Skills: {', '.join(profile.all_skills_flat[:10])}\n"
                f"JD Requires: {', '.join(jd_skills[:10])}\n\n"
                f"Make it concise, ATS-friendly, and highlight relevant experience. "
                f"Do NOT include contact info. Only return the summary text."
            )
            response = ollama.chat(
                model=settings.llm.ollama_model,
                messages=[{"role": "user", "content": prompt}],
            )
            return response["message"]["content"].strip()
        except Exception as e:
            logger.warning(f"Ollama failed: {e}")
            raise

    def _openai_summary(self, profile, job_title, company, jd_skills) -> str:
        """Generate summary via OpenAI API."""
        try:
            from openai import OpenAI
            client = OpenAI(api_key=settings.llm.openai_api_key)
            prompt = (
                f"Write a 2-3 sentence professional resume summary for:\n"
                f"Target: {job_title} at {company}\n"
                f"Skills: {', '.join(profile.all_skills_flat[:10])}\n"
                f"JD Needs: {', '.join(jd_skills[:10])}\n"
                f"Only return the summary text, nothing else."
            )
            response = client.chat.completions.create(
                model=settings.llm.openai_model,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=200,
                temperature=0.7,
            )
            return response.choices[0].message.content.strip()
        except Exception as e:
            logger.warning(f"OpenAI failed: {e}")
            raise

    def _auto_improve(
        self,
        content: dict,
        ats_result: dict,
        jd_skills: list[str],
        jd_keywords: list[str],
    ) -> dict:
        """Auto-improve resume based on ATS suggestions."""
        keyword_info = ats_result.get("keyword_analysis", {})
        missing = keyword_info.get("missing", [])

        if missing:
            # Inject missing keywords into the skills section
            if "additional" not in content["skills"]:
                content["skills"]["additional"] = []
            content["skills"]["additional"].extend(missing[:5])
            content["skills_flat"].extend(missing[:5])

        return content

    def _render_html(self, content: dict) -> str:
        """Render resume HTML from Jinja2 template."""
        try:
            template = self.env.get_template("resume_template.html")
            return template.render(**content)
        except Exception as e:
            logger.error(f"Template rendering failed: {e}")
            return self._fallback_render(content)

    def _fallback_render(self, content: dict) -> str:
        """Simple HTML fallback if template is broken."""
        return f"""
        <html><body>
        <h1>{content.get('name', 'Name')}</h1>
        <p>{content.get('email', '')} | {content.get('phone', '')}</p>
        <h2>Summary</h2>
        <p>{content.get('summary', '')}</p>
        <h2>Skills</h2>
        <p>{', '.join(content.get('skills_flat', []))}</p>
        </body></html>
        """

    def _save_html(
        self, html: str, job_id: int | None, title: str, company: str
    ) -> Path:
        """Save generated resume to file."""
        from utils.helpers import safe_filename

        if job_id:
            filename = f"resume_{job_id}_{safe_filename(company)}.html"
        else:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"resume_{timestamp}_{safe_filename(title)}.html"

        file_path = self.output_dir / filename
        file_path.write_text(html, encoding="utf-8")
        logger.info(f"💾 Resume saved: {file_path}")
        return file_path

    def _ensure_default_template(self):
        """Create default resume template if it doesn't exist."""
        template_path = self.template_dir / "resume_template.html"
        if template_path.exists():
            return

        template = '''<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>{{ name }} - Resume</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body {
            font-family: 'Calibri', 'Arial', sans-serif;
            font-size: 11pt;
            line-height: 1.4;
            color: #333;
            max-width: 800px;
            margin: 0 auto;
            padding: 20px 40px;
        }
        h1 {
            font-size: 22pt;
            color: #1a1a1a;
            text-align: center;
            margin-bottom: 5px;
        }
        .contact {
            text-align: center;
            font-size: 10pt;
            color: #555;
            margin-bottom: 15px;
        }
        .contact a { color: #0066cc; text-decoration: none; }
        h2 {
            font-size: 13pt;
            color: #1a1a1a;
            border-bottom: 1.5px solid #333;
            padding-bottom: 3px;
            margin-top: 14px;
            margin-bottom: 8px;
            text-transform: uppercase;
            letter-spacing: 1px;
        }
        .summary {
            font-size: 10.5pt;
            color: #444;
            margin-bottom: 5px;
        }
        .skill-category {
            margin-bottom: 3px;
        }
        .skill-category strong {
            color: #1a1a1a;
        }
        .exp-header {
            display: flex;
            justify-content: space-between;
            margin-bottom: 3px;
        }
        .exp-title { font-weight: bold; color: #1a1a1a; }
        .exp-date { color: #666; font-style: italic; }
        .exp-company { color: #444; }
        ul {
            margin-left: 20px;
            margin-bottom: 8px;
        }
        li {
            margin-bottom: 3px;
            font-size: 10.5pt;
        }
        .project-tech {
            color: #666;
            font-size: 9.5pt;
            font-style: italic;
        }
    </style>
</head>
<body>

<!-- Header -->
<h1>{{ name }}</h1>
<div class="contact">
    {{ email }}
    {% if phone %} | {{ phone }}{% endif %}
    {% if linkedin %} | <a href="{{ linkedin }}">LinkedIn</a>{% endif %}
    {% if github %} | <a href="{{ github }}">GitHub</a>{% endif %}
    {% if location %} | {{ location }}{% endif %}
</div>

<!-- Professional Summary -->
<h2>Professional Summary</h2>
<p class="summary">{{ summary }}</p>

<!-- Technical Skills -->
<h2>Technical Skills</h2>
{% for category, skill_list in skills.items() %}
<div class="skill-category">
    <strong>{{ category | replace("_", " ") | title }}:</strong>
    {{ skill_list | join(", ") }}
</div>
{% endfor %}

<!-- Experience -->
{% if experience %}
<h2>Experience</h2>
{% for exp in experience %}
<div class="experience">
    <div class="exp-header">
        <span class="exp-title">{{ exp.title }}</span>
        <span class="exp-date">{{ exp.start_date }} – {{ exp.end_date | default("Present") }}</span>
    </div>
    <div class="exp-company">{{ exp.company }}{% if exp.location %}, {{ exp.location }}{% endif %}</div>
    <ul>
    {% for bullet in exp.bullets %}
        <li>{{ bullet }}</li>
    {% endfor %}
    </ul>
</div>
{% endfor %}
{% endif %}

<!-- Projects -->
{% if projects %}
<h2>Projects</h2>
{% for proj in projects %}
<div class="project">
    <div class="exp-header">
        <span class="exp-title">{{ proj.name }}</span>
        {% if proj.github_link %}<a href="{{ proj.github_link }}" style="font-size:9pt;color:#0066cc;">GitHub</a>{% endif %}
    </div>
    <div class="project-tech">Tech: {{ proj.tech | join(", ") }}</div>
    <ul>
    {% for bullet in proj.bullets %}
        <li>{{ bullet }}</li>
    {% endfor %}
    </ul>
</div>
{% endfor %}
{% endif %}

<!-- Education -->
{% if education %}
<h2>Education</h2>
{% for edu in education %}
<div class="education">
    <div class="exp-header">
        <span class="exp-title">{{ edu.degree }}</span>
        <span class="exp-date">{{ edu.start_year }} – {{ edu.end_year }}</span>
    </div>
    <div class="exp-company">{{ edu.institution }}{% if edu.location %}, {{ edu.location }}{% endif %}</div>
    {% if edu.gpa %}<div style="font-size:10pt;color:#555;">GPA: {{ edu.gpa }}</div>{% endif %}
</div>
{% endfor %}
{% endif %}

<!-- Certifications -->
{% if certifications %}
<h2>Certifications</h2>
<ul>
{% for cert in certifications %}
    <li><strong>{{ cert.name }}</strong> — {{ cert.issuer }} ({{ cert.year }})</li>
{% endfor %}
</ul>
{% endif %}

</body>
</html>'''

        template_path.write_text(template, encoding="utf-8")
        logger.info(f"📄 Default resume template created: {template_path}")


# ─── Module convenience ──────────────────────────────
_generator = None


def get_generator() -> ResumeGenerator:
    global _generator
    if _generator is None:
        _generator = ResumeGenerator()
    return _generator
