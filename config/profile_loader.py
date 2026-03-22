"""
User Profile Loader
Loads and validates user profile data from JSON config.
"""

import json
from pathlib import Path
from typing import Any
from loguru import logger


PROFILE_PATH = Path(__file__).parent / "user_profile.json"


class UserProfile:
    """Represents the user's professional profile for resume generation."""

    def __init__(self, data: dict[str, Any]):
        self.name: str = data.get("name", "")
        self.email: str = data.get("email", "")
        self.phone: str = data.get("phone", "")
        self.linkedin: str = data.get("linkedin", "")
        self.github: str = data.get("github", "")
        self.portfolio: str = data.get("portfolio", "")
        self.location: str = data.get("location", "")
        self.summary: str = data.get("summary", "")
        self.skills: dict[str, list[str]] = data.get("skills", {})
        self.experience: list[dict] = data.get("experience", [])
        self.projects: list[dict] = data.get("projects", [])
        self.education: list[dict] = data.get("education", [])
        self.certifications: list[dict] = data.get("certifications", [])
        self.target_roles: list[str] = data.get("target_roles", [])
        self.target_keywords: list[str] = data.get("target_keywords", [])
        self.preferred_locations: list[str] = data.get("preferred_locations", [])

    @property
    def all_skills_flat(self) -> list[str]:
        """Return flattened list of all skills across categories."""
        flat = []
        for category_skills in self.skills.values():
            flat.extend(category_skills)
        return flat

    @property
    def skill_count(self) -> int:
        return len(self.all_skills_flat)

    @property
    def project_count(self) -> int:
        return len(self.projects)

    def get_projects_by_keywords(self, keywords: list[str]) -> list[dict]:
        """Return projects that match any of the given keywords."""
        matched = []
        keywords_lower = [k.lower() for k in keywords]
        for project in self.projects:
            project_keywords = [k.lower() for k in project.get("keywords", [])]
            project_tech = [t.lower() for t in project.get("tech", [])]
            all_project_terms = project_keywords + project_tech

            if any(kw in term for kw in keywords_lower for term in all_project_terms):
                matched.append(project)
        return matched

    def validate(self) -> dict[str, Any]:
        """Validate profile completeness and return status."""
        issues = []
        warnings = []

        # Critical fields
        if not self.name or self.name == "Your Full Name":
            issues.append("❌ Name is not set")
        if not self.email or "example" in self.email:
            issues.append("❌ Email is not set")
        if not self.phone or "XXXX" in self.phone:
            issues.append("❌ Phone is not set")

        # Important fields
        if not self.skills:
            issues.append("❌ No skills listed")
        elif self.skill_count < 5:
            warnings.append("⚠️ Very few skills listed — add more for better matching")

        if not self.projects:
            issues.append("❌ No projects listed")
        elif self.project_count < 2:
            warnings.append("⚠️ Only 1 project — add more for stronger resume")

        if not self.experience:
            warnings.append("⚠️ No experience listed (OK if fresher)")

        if not self.education:
            issues.append("❌ No education listed")

        if not self.target_roles:
            warnings.append("⚠️ No target roles set — won't know what to scrape")

        is_valid = len(issues) == 0

        return {
            "valid": is_valid,
            "issues": issues,
            "warnings": warnings,
            "stats": {
                "skills": self.skill_count,
                "projects": self.project_count,
                "experience": len(self.experience),
                "certifications": len(self.certifications),
            }
        }

    def __repr__(self):
        return (
            f"UserProfile(name='{self.name}', "
            f"skills={self.skill_count}, "
            f"projects={self.project_count})"
        )


def load_profile(path: Path | None = None) -> UserProfile:
    """Load user profile from JSON file."""
    profile_path = path or PROFILE_PATH

    if not profile_path.exists():
        logger.error(f"Profile not found at: {profile_path}")
        raise FileNotFoundError(
            f"User profile not found at {profile_path}. "
            f"Please create it from the template."
        )

    try:
        with open(profile_path, "r", encoding="utf-8") as f:
            data = json.load(f)
        logger.info(f"✅ Profile loaded: {data.get('name', 'Unknown')}")
        return UserProfile(data)
    except json.JSONDecodeError as e:
        logger.error(f"Invalid JSON in profile: {e}")
        raise ValueError(f"Profile JSON is invalid: {e}")


# Quick access — import and use directly
def get_profile() -> UserProfile:
    """Get the default user profile (convenience function)."""
    return load_profile()
