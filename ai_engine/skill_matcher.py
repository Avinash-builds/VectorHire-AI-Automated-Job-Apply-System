"""
Semantic Skill Matching Engine
Compares user skills vs job requirements using cosine similarity.

Key Feature: "CNN, RNN" → matches "Deep Learning" (semantic, not keyword)

✅ Zero API cost — uses Sentence Transformers locally.
"""

import numpy as np
from typing import Any
from loguru import logger

from ai_engine.embeddings import get_engine


class SkillMatcher:
    """
    Semantic skill matching using vector similarity.
    Goes beyond keyword matching to understand conceptual relationships.
    """

    # Skills that are semantically related but written differently
    # This boosts matching for common synonyms
    SKILL_SYNONYMS = {
        "deep learning": ["cnn", "rnn", "lstm", "neural networks", "transformer"],
        "machine learning": ["ml", "supervised learning", "unsupervised learning", "classification", "regression"],
        "natural language processing": ["nlp", "text mining", "text analysis", "sentiment analysis"],
        "computer vision": ["cv", "image processing", "object detection", "image recognition"],
        "cloud computing": ["aws", "azure", "gcp", "google cloud", "cloud"],
        "data engineering": ["etl", "data pipeline", "data warehouse", "airflow"],
        "web development": ["html", "css", "javascript", "react", "frontend", "backend"],
        "devops": ["ci/cd", "docker", "kubernetes", "jenkins", "deployment"],
        "generative ai": ["llm", "gpt", "chatgpt", "langchain", "prompt engineering"],
    }

    def __init__(self):
        self.engine = get_engine()

    def match(
        self,
        user_skills: list[str],
        jd_skills: list[str],
        threshold: float = 0.5,
    ) -> dict[str, Any]:
        """
        Match user skills against job description skills.

        Args:
            user_skills: List of user's skills
            jd_skills: List of skills required by the job
            threshold: Minimum similarity score to count as a match (0-1)

        Returns:
            {
                "score": float (0-100),
                "matched": [{"user_skill": str, "jd_skill": str, "similarity": float}],
                "missing": [str],
                "extra": [str],
                "suggestions": [str],
                "breakdown": {"exact": int, "semantic": int, "missing": int}
            }
        """
        if not user_skills or not jd_skills:
            logger.warning("⚠️ Empty skill list provided to matcher")
            return self._empty_result()

        # Normalize
        user_lower = [s.strip().lower() for s in user_skills if s.strip()]
        jd_lower = [s.strip().lower() for s in jd_skills if s.strip()]

        # Step 1: Find exact matches (fast, no AI needed)
        exact_matches = self._find_exact_matches(user_lower, jd_lower)

        # Step 2: Find synonym matches
        synonym_matches = self._find_synonym_matches(user_lower, jd_lower, exact_matches)

        # Step 3: Semantic matching for remaining (uses embeddings)
        already_matched_jd = (
            {m["jd_skill"] for m in exact_matches} |
            {m["jd_skill"] for m in synonym_matches}
        )
        remaining_jd = [s for s in jd_lower if s not in already_matched_jd]
        semantic_matches = self._find_semantic_matches(
            user_lower, remaining_jd, threshold
        )

        # Combine all matches
        all_matches = exact_matches + synonym_matches + semantic_matches
        matched_jd_skills = {m["jd_skill"] for m in all_matches}
        missing_skills = [s for s in jd_lower if s not in matched_jd_skills]

        # Extra skills user has but JD doesn't need
        matched_user_skills = {m["user_skill"] for m in all_matches}
        extra_skills = [s for s in user_lower if s not in matched_user_skills]

        # Calculate overall score
        if len(jd_lower) > 0:
            score = (len(matched_jd_skills) / len(jd_lower)) * 100
        else:
            score = 0.0

        # Generate suggestions
        suggestions = self._generate_suggestions(missing_skills, score)

        result = {
            "score": round(score, 1),
            "matched": all_matches,
            "matched_skills": sorted(matched_jd_skills),
            "missing": sorted(missing_skills),
            "extra": sorted(extra_skills),
            "suggestions": suggestions,
            "breakdown": {
                "exact": len(exact_matches),
                "synonym": len(synonym_matches),
                "semantic": len(semantic_matches),
                "missing": len(missing_skills),
                "total_jd": len(jd_lower),
                "total_user": len(user_lower),
            },
        }

        logger.info(
            f"🎯 Match score: {result['score']}% "
            f"(exact={len(exact_matches)}, "
            f"semantic={len(synonym_matches) + len(semantic_matches)}, "
            f"missing={len(missing_skills)})"
        )

        return result

    def _find_exact_matches(
        self, user: list[str], jd: list[str]
    ) -> list[dict]:
        """Find exact skill matches (case-insensitive)."""
        matches = []
        for jd_skill in jd:
            if jd_skill in user:
                matches.append({
                    "user_skill": jd_skill,
                    "jd_skill": jd_skill,
                    "similarity": 1.0,
                    "match_type": "exact",
                })
        return matches

    def _find_synonym_matches(
        self, user: list[str], jd: list[str], already_matched: list[dict]
    ) -> list[dict]:
        """Find matches through known synonyms."""
        matched_jd = {m["jd_skill"] for m in already_matched}
        matches = []

        for jd_skill in jd:
            if jd_skill in matched_jd:
                continue

            for parent, synonyms in self.SKILL_SYNONYMS.items():
                # Check if JD skill is parent and user has a synonym
                if jd_skill == parent:
                    for user_skill in user:
                        if user_skill in synonyms:
                            matches.append({
                                "user_skill": user_skill,
                                "jd_skill": jd_skill,
                                "similarity": 0.85,
                                "match_type": "synonym",
                            })
                            matched_jd.add(jd_skill)
                            break

                # Check if JD skill is a synonym and user has the parent
                if jd_skill in synonyms and parent in user:
                    matches.append({
                        "user_skill": parent,
                        "jd_skill": jd_skill,
                        "similarity": 0.85,
                        "match_type": "synonym",
                    })
                    matched_jd.add(jd_skill)

        return matches

    def _find_semantic_matches(
        self, user: list[str], jd: list[str], threshold: float
    ) -> list[dict]:
        """Find matches using vector similarity."""
        if not user or not jd:
            return []

        matches = []

        try:
            # Encode all skills
            user_vecs = self.engine.encode(user)
            jd_vecs = self.engine.encode(jd)

            # Compute similarity matrix (user × jd)
            similarity_matrix = np.dot(user_vecs, jd_vecs.T)

            # For each JD skill, find best matching user skill
            matched_jd_indices = set()
            for jd_idx in range(len(jd)):
                best_user_idx = np.argmax(similarity_matrix[:, jd_idx])
                best_score = similarity_matrix[best_user_idx, jd_idx]

                if best_score >= threshold:
                    matches.append({
                        "user_skill": user[best_user_idx],
                        "jd_skill": jd[jd_idx],
                        "similarity": round(float(best_score), 3),
                        "match_type": "semantic",
                    })
                    matched_jd_indices.add(jd_idx)

        except Exception as e:
            logger.error(f"Semantic matching failed: {e}")

        return matches

    def _generate_suggestions(
        self, missing: list[str], score: float
    ) -> list[str]:
        """Generate actionable suggestions based on gaps."""
        suggestions = []

        if score >= 90:
            suggestions.append("🟢 Excellent match! Your skills align very well.")
        elif score >= 70:
            suggestions.append("🟡 Good match. Consider adding missing skills to strengthen.")
        elif score >= 50:
            suggestions.append("🟠 Moderate match. Focus on acquiring key missing skills.")
        else:
            suggestions.append("🔴 Low match. This role requires significant skill building.")

        if missing:
            top_missing = missing[:5]
            suggestions.append(
                f"📌 Add these skills to your resume: {', '.join(top_missing)}"
            )

            # Check for high-value skill categories
            ml_missing = [s for s in missing if any(
                kw in s for kw in ["learning", "ai", "model", "neural"]
            )]
            cloud_missing = [s for s in missing if any(
                kw in s for kw in ["aws", "azure", "gcp", "cloud", "docker"]
            )]

            if ml_missing:
                suggestions.append(
                    f"🧠 ML skills gap: Consider learning {', '.join(ml_missing[:3])}"
                )
            if cloud_missing:
                suggestions.append(
                    f"☁️ Cloud skills gap: Consider learning {', '.join(cloud_missing[:3])}"
                )

        return suggestions

    def _empty_result(self) -> dict[str, Any]:
        """Return empty match result."""
        return {
            "score": 0.0,
            "matched": [],
            "matched_skills": [],
            "missing": [],
            "extra": [],
            "suggestions": ["⚠️ No skills provided for matching"],
            "breakdown": {
                "exact": 0, "synonym": 0, "semantic": 0,
                "missing": 0, "total_jd": 0, "total_user": 0,
            },
        }


# ─── Module-level convenience ────────────────────────
_matcher = None


def get_matcher() -> SkillMatcher:
    """Get or create the skill matcher (singleton)."""
    global _matcher
    if _matcher is None:
        _matcher = SkillMatcher()
    return _matcher


def match_skills(user_skills: list[str], jd_skills: list[str]) -> dict[str, Any]:
    """Convenience function: match skills and return result."""
    return get_matcher().match(user_skills, jd_skills)
