"""
Gemini AI Module — Fast AI Processing via Google Gemini API
Provides JD analysis, skill matching, resume optimization, cover letter generation,
and interview prep using Gemini for speed when local models are slow.
"""

import json
import os
from loguru import logger


class GeminiAI:
    """
    Google Gemini API wrapper for fast AI processing.
    Falls back gracefully if API key is missing.
    """

    def __init__(self, api_key: str = ""):
        self.api_key = api_key or os.getenv("GEMINI_API_KEY", "")
        self._model = None
        self.available = False

        if self.api_key:
            try:
                import google.generativeai as genai
                genai.configure(api_key=self.api_key)
                self._model = genai.GenerativeModel("gemini-2.0-flash")
                self.available = True
                logger.info("✅ Gemini AI initialized (gemini-2.0-flash)")
            except Exception as e:
                logger.warning(f"⚠️ Gemini init failed: {e}")
        else:
            logger.debug("📵 Gemini AI disabled (no API key)")

    def _call(self, prompt: str) -> str:
        """Make a Gemini API call."""
        if not self.available or not self._model:
            return ""
        try:
            response = self._model.generate_content(prompt)
            return response.text
        except Exception as e:
            logger.error(f"Gemini API error: {e}")
            return ""

    def _parse_json(self, text: str) -> dict:
        """Extract JSON from Gemini response."""
        try:
            # Try direct parse
            return json.loads(text)
        except json.JSONDecodeError:
            # Try extracting from markdown code block
            if "```json" in text:
                json_str = text.split("```json")[1].split("```")[0].strip()
                return json.loads(json_str)
            elif "```" in text:
                json_str = text.split("```")[1].split("```")[0].strip()
                return json.loads(json_str)
            return {}

    # ─── JD Analysis ─────────────────────────────────

    def analyze_jd(self, jd_text: str) -> dict:
        """Analyze job description using Gemini."""
        prompt = f"""Analyze this job description and extract structured data.
Return ONLY valid JSON with this exact structure:
{{
    "title": "job title",
    "company": "company name",
    "skills": ["skill1", "skill2"],
    "tools": ["tool1", "tool2"],
    "experience_required": "X years",
    "education": "requirement",
    "key_responsibilities": ["resp1", "resp2"],
    "keywords": ["keyword1", "keyword2"],
    "summary": "2-3 sentence summary"
}}

Job Description:
{jd_text[:3000]}"""

        result = self._call(prompt)
        if result:
            parsed = self._parse_json(result)
            if parsed:
                logger.info(f"🧠 Gemini analyzed JD: {len(parsed.get('skills', []))} skills found")
                return parsed
        return {}

    # ─── Skill Matching ──────────────────────────────

    def match_skills(self, user_skills: list[str], jd_skills: list[str]) -> dict:
        """Match user skills against JD requirements using Gemini."""
        prompt = f"""Compare these two skill sets and provide a match analysis.
Return ONLY valid JSON:
{{
    "matched_skills": ["skills that match"],
    "missing_skills": ["skills the user is missing"],
    "partial_matches": ["skills that partially match"],
    "match_score": 85.0,
    "recommendations": ["recommendation1", "recommendation2"]
}}

User Skills: {json.dumps(user_skills[:30])}
JD Required Skills: {json.dumps(jd_skills[:30])}"""

        result = self._call(prompt)
        if result:
            parsed = self._parse_json(result)
            if parsed:
                logger.info(f"🎯 Gemini match: {parsed.get('match_score', 0)}%")
                return parsed
        return {}

    # ─── Resume Optimization ─────────────────────────

    def optimize_resume(self, resume_text: str, jd_text: str) -> dict:
        """Get ATS optimization suggestions using Gemini."""
        prompt = f"""You are an ATS resume optimization expert. Analyze this resume against the job description.
Return ONLY valid JSON:
{{
    "ats_score": 75,
    "grade": "B",
    "keyword_matches": ["matched keywords"],
    "missing_keywords": ["keywords to add"],
    "suggestions": [
        "Specific improvement 1",
        "Specific improvement 2"
    ],
    "optimized_summary": "An ATS-optimized professional summary for this candidate",
    "section_scores": {{
        "keywords": 80,
        "formatting": 70,
        "experience": 85,
        "skills": 75
    }}
}}

Resume:
{resume_text[:2000]}

Job Description:
{jd_text[:2000]}"""

        result = self._call(prompt)
        if result:
            parsed = self._parse_json(result)
            if parsed:
                logger.info(f"📊 Gemini ATS score: {parsed.get('ats_score', 0)}%")
                return parsed
        return {}

    # ─── Resume Generation ───────────────────────────

    def generate_resume_content(self, profile: dict, jd_data: dict) -> dict:
        """Generate ATS-optimized resume content using Gemini."""
        prompt = f"""Generate ATS-optimized resume content tailored to this job.
Return ONLY valid JSON:
{{
    "professional_summary": "3-4 sentence ATS-friendly summary",
    "skills_section": ["Skill 1", "Skill 2"],
    "experience_bullets": [
        "Achievement-focused bullet point with metrics",
        "Another quantified achievement"
    ],
    "projects": [
        {{
            "name": "Project Name",
            "description": "1-2 sentence description with relevant tech",
            "technologies": ["tech1", "tech2"]
        }}
    ],
    "tailored_keywords": ["keyword1", "keyword2"]
}}

Candidate Profile:
{json.dumps(profile, default=str)[:1500]}

Target Job:
{json.dumps(jd_data, default=str)[:1500]}"""

        result = self._call(prompt)
        if result:
            parsed = self._parse_json(result)
            if parsed:
                logger.info("📝 Gemini generated resume content")
                return parsed
        return {}

    # ─── Cover Letter ────────────────────────────────

    def generate_cover_letter(self, profile: dict, jd_data: dict) -> str:
        """Generate a personalized cover letter."""
        prompt = f"""Write a professional, personalized cover letter for this job application.
The letter should be 3-4 paragraphs, highlighting relevant experience and enthusiasm.
Do NOT include any JSON formatting, just the cover letter text.

Candidate: {json.dumps(profile, default=str)[:1000]}
Job: {json.dumps(jd_data, default=str)[:1000]}"""

        result = self._call(prompt)
        if result:
            logger.info("✉️ Gemini generated cover letter")
            return result.strip()
        return ""

    # ─── Interview Prep ──────────────────────────────

    def predict_interview_questions(self, jd_data: dict, user_skills: list[str]) -> dict:
        """Predict interview questions using Gemini."""
        prompt = f"""Based on this job and candidate skills, predict likely interview questions.
Return ONLY valid JSON:
{{
    "technical_questions": [
        {{"question": "Q1", "difficulty": "Medium", "tip": "How to answer"}},
        {{"question": "Q2", "difficulty": "Hard", "tip": "How to answer"}}
    ],
    "behavioral_questions": [
        {{"question": "Q1", "tip": "Use STAR method"}}
    ],
    "preparation_tips": ["tip1", "tip2"],
    "focus_areas": ["area1", "area2"]
}}

Job: {json.dumps(jd_data, default=str)[:1500]}
Candidate Skills: {json.dumps(user_skills[:20])}"""

        result = self._call(prompt)
        if result:
            parsed = self._parse_json(result)
            if parsed:
                total = len(parsed.get("technical_questions", [])) + len(parsed.get("behavioral_questions", []))
                logger.info(f"🎓 Gemini predicted {total} interview questions")
                return parsed
        return {}


# ─── Singleton ───────────────────────────────────────

_gemini = None


def get_gemini() -> GeminiAI:
    """Get singleton Gemini AI instance."""
    global _gemini
    if _gemini is None:
        _gemini = GeminiAI()
    return _gemini
