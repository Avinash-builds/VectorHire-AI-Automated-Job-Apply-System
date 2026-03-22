"""
AI Cover Letter Generator
Creates tailored cover letters using templates or LLM.

Mode 1: Template-based (FREE)
Mode 2: LLM-enhanced (Ollama local or OpenAI)
"""

from datetime import datetime
from pathlib import Path
from typing import Any
from loguru import logger

from config.settings import settings
from config.profile_loader import UserProfile


class CoverLetterGenerator:
    """
    Generate personalized cover letters per job application.
    """

    def __init__(self):
        self.output_dir = settings.cover_letters_dir
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def generate(
        self,
        profile: UserProfile,
        job_title: str,
        company: str,
        jd_skills: list[str],
        matched_skills: list[str],
        job_description: str = "",
        use_llm: bool = False,
    ) -> dict[str, Any]:
        """
        Generate a cover letter.

        Returns:
            {
                "content": str,
                "file_path": str,
                "word_count": int,
                "method": str,
            }
        """
        logger.info(f"✉️ Generating cover letter for: {job_title} @ {company}")

        if use_llm:
            try:
                content = self._generate_llm(
                    profile, job_title, company, jd_skills,
                    matched_skills, job_description
                )
                method = "llm"
            except Exception as e:
                logger.warning(f"LLM failed, using template: {e}")
                content = self._generate_template(
                    profile, job_title, company, matched_skills
                )
                method = "template_fallback"
        else:
            content = self._generate_template(
                profile, job_title, company, matched_skills
            )
            method = "template"

        # Save to file
        file_path = self._save(content, job_title, company)

        result = {
            "content": content,
            "file_path": str(file_path),
            "word_count": len(content.split()),
            "method": method,
        }

        logger.info(
            f"✅ Cover letter generated: {result['word_count']} words ({method})"
        )
        return result

    def _generate_template(
        self,
        profile: UserProfile,
        job_title: str,
        company: str,
        matched_skills: list[str],
    ) -> str:
        """Generate cover letter from template (free, no API)."""
        top_skills = ", ".join(matched_skills[:5]) if matched_skills else "relevant technical skills"
        project_mention = ""
        if profile.projects:
            proj = profile.projects[0]
            project_mention = (
                f"In my project '{proj['name']}', I applied {', '.join(proj.get('tech', [])[:3])} "
                f"to build a production-grade solution, demonstrating my ability to deliver "
                f"end-to-end implementations."
            )

        today = datetime.now().strftime("%B %d, %Y")

        return f"""Dear Hiring Manager,

I am writing to express my strong interest in the {job_title} position at {company}. As a {profile.education[0].get('degree', 'Computer Science')} student with hands-on experience in {top_skills}, I am confident in my ability to contribute meaningfully to your team.

My technical background spans {top_skills}, with practical experience building real-world applications. {project_mention}

What excites me most about this role at {company} is the opportunity to apply my skills in a production environment and collaborate with experienced professionals. I am a quick learner who thrives in challenging, fast-paced settings and am eager to grow with your team.

I look forward to the opportunity to discuss how my skills and enthusiasm align with your team's needs.

Best regards,
{profile.name}
{profile.email}
{profile.phone}"""

    def _generate_llm(
        self,
        profile: UserProfile,
        job_title: str,
        company: str,
        jd_skills: list[str],
        matched_skills: list[str],
        job_description: str,
    ) -> str:
        """Generate cover letter using LLM."""
        prompt = (
            f"Write a professional, concise cover letter (200-250 words) for:\n\n"
            f"Applicant: {profile.name}\n"
            f"Role: {job_title} at {company}\n"
            f"Key Skills: {', '.join(matched_skills[:8])}\n"
            f"Top Project: {profile.projects[0]['name'] if profile.projects else 'N/A'}\n"
            f"Education: {profile.education[0].get('degree', 'CS') if profile.education else 'CS'}\n\n"
            f"Job Description Summary:\n{job_description[:500]}\n\n"
            f"Rules:\n"
            f"- Professional but enthusiastic tone\n"
            f"- Mention 2-3 specific technical skills that match the JD\n"
            f"- Reference one relevant project briefly\n"
            f"- Keep it under 250 words\n"
            f"- Include a proper greeting and sign-off\n"
            f"- Do NOT use generic filler phrases\n"
        )

        if settings.llm.use_local_llm:
            import ollama
            response = ollama.chat(
                model=settings.llm.ollama_model,
                messages=[{"role": "user", "content": prompt}],
            )
            return response["message"]["content"].strip()
        else:
            from openai import OpenAI
            client = OpenAI(api_key=settings.llm.openai_api_key)
            response = client.chat.completions.create(
                model=settings.llm.openai_model,
                messages=[{"role": "user", "content": prompt}],
                max_tokens=400,
                temperature=0.7,
            )
            return response.choices[0].message.content.strip()

    def _save(self, content: str, job_title: str, company: str) -> Path:
        """Save cover letter to file."""
        from utils.helpers import safe_filename

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filename = f"cover_{timestamp}_{safe_filename(company)}.txt"
        file_path = self.output_dir / filename
        file_path.write_text(content, encoding="utf-8")
        return file_path


# ─── Module convenience ──────────────────────────────
_generator = None


def get_cover_letter_generator() -> CoverLetterGenerator:
    global _generator
    if _generator is None:
        _generator = CoverLetterGenerator()
    return _generator
