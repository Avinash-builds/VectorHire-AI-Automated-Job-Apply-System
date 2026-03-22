"""
Interview Question Predictor — AI-powered Interview Preparation
Predicts likely interview questions based on job description, required skills,
and the user's profile gaps. Provides model answers and preparation tips.
"""

from loguru import logger


# ─── Question Templates by Category ─────────────────

QUESTION_BANK = {
    "behavioral": [
        "Tell me about a time you faced a challenging technical problem and how you solved it.",
        "Describe a situation where you had to work with a difficult team member.",
        "Give an example of when you took initiative on a project.",
        "Tell me about a time you failed and what you learned from it.",
        "How do you handle tight deadlines and competing priorities?",
        "Describe a situation where you had to learn a new technology quickly.",
        "Tell me about your most impactful project and your role in it.",
        "How do you approach code reviews and giving constructive feedback?",
    ],
    "technical_general": [
        "Explain the difference between supervised and unsupervised learning.",
        "What is the bias-variance tradeoff?",
        "How do you handle imbalanced datasets?",
        "Explain cross-validation and why it's important.",
        "What metrics do you use to evaluate model performance?",
        "Describe your approach to feature engineering.",
        "How do you deploy ML models to production?",
        "Explain the concept of regularization.",
    ],
    "system_design": [
        "Design a real-time recommendation system.",
        "How would you build a scalable data pipeline?",
        "Design an A/B testing framework.",
        "How would you architect a fraud detection system?",
        "Design a search ranking system.",
        "How would you build a feature store?",
    ],
    "coding": [
        "Implement a function to find the longest common subsequence.",
        "Write code to detect cycles in a linked list.",
        "Implement a basic neural network from scratch.",
        "Write a function to perform matrix multiplication efficiently.",
        "Implement a caching mechanism with LRU eviction.",
        "Write code to parse and analyze log files.",
    ],
    "domain_ml": [
        "Explain how transformers work and their advantages over RNNs.",
        "What is transfer learning and when would you use it?",
        "Describe the architecture of a CNN and its applications.",
        "How do you handle concept drift in production ML models?",
        "Explain gradient descent variants (SGD, Adam, RMSprop).",
        "What are GANs and their practical applications?",
    ],
    "domain_data": [
        "How do you approach exploratory data analysis?",
        "Explain the ETL process and tools you've used.",
        "How do you ensure data quality in a pipeline?",
        "Describe your experience with SQL optimization.",
        "How do you handle missing data in large datasets?",
        "What's your approach to data governance?",
    ],
    "domain_backend": [
        "Explain RESTful API design principles.",
        "How do you handle database migrations in production?",
        "Describe your experience with microservices architecture.",
        "How do you implement authentication and authorization?",
        "Explain caching strategies you've implemented.",
        "How do you handle concurrency in web applications?",
    ],
}

SKILL_QUESTION_MAP = {
    "python": [
        "Explain Python's GIL and its impact on multi-threading.",
        "What are decorators and how have you used them?",
        "Explain the difference between generators and iterators.",
        "How do you handle memory management in Python?",
    ],
    "tensorflow": [
        "Compare TensorFlow's eager vs graph execution modes.",
        "How do you optimize TensorFlow model training?",
        "Explain TensorFlow Serving for model deployment.",
    ],
    "pytorch": [
        "How does PyTorch's autograd work?",
        "Explain the difference between nn.Module and nn.Sequential.",
        "How do you handle distributed training in PyTorch?",
    ],
    "docker": [
        "Explain Docker networking and container orchestration.",
        "How do you optimize Docker image sizes?",
        "Describe your CI/CD pipeline using Docker.",
    ],
    "kubernetes": [
        "Explain Kubernetes pod lifecycle.",
        "How do you handle scaling in Kubernetes?",
        "Describe your experience with Helm charts.",
    ],
    "sql": [
        "Explain window functions with examples.",
        "How do you optimize slow SQL queries?",
        "Describe the differences between indexes types.",
    ],
    "aws": [
        "Compare EC2, Lambda, and ECS for ML workloads.",
        "How do you set up a data lake on AWS?",
        "Explain SageMaker's training and deployment workflow.",
    ],
    "machine learning": [
        "Walk me through your end-to-end ML project workflow.",
        "How do you select the right model for a problem?",
        "Explain ensemble methods and when to use them.",
    ],
    "deep learning": [
        "Explain batch normalization and its benefits.",
        "How do you prevent overfitting in deep networks?",
        "What are attention mechanisms and self-attention?",
    ],
    "nlp": [
        "Explain word embeddings (Word2Vec, GloVe, BERT).",
        "How do you handle tokenization for different languages?",
        "Describe your experience with text classification.",
    ],
    "computer vision": [
        "Explain object detection architectures (YOLO, SSD, Faster R-CNN).",
        "How do you handle data augmentation for images?",
        "Describe transfer learning with pre-trained vision models.",
    ],
}


class InterviewPredictor:
    """
    Predicts interview questions based on job description and skills.

    Strategies:
    1. Skill-based: Map required skills to common questions
    2. Domain-based: Select questions by job domain
    3. Gap-based: Focus on missing skills the candidate needs to prepare for
    4. Behavioral: Always include common behavioral questions
    """

    def predict(
        self,
        jd_skills: list[str],
        matched_skills: list[str] | None = None,
        missing_skills: list[str] | None = None,
        domain: str = "general",
        job_title: str = "",
        company: str = "",
        max_questions: int = 15,
    ) -> dict:
        """
        Predict interview questions.

        Returns:
            {
                "questions": list of question dicts,
                "preparation_tips": list of tips,
                "focus_areas": list of areas to prepare,
                "total": int,
            }
        """
        questions = []
        matched = matched_skills or []
        missing = missing_skills or []

        # 1. Behavioral (always 2-3)
        behavioral = QUESTION_BANK["behavioral"][:3]
        for q in behavioral:
            questions.append({
                "question": q,
                "category": "Behavioral",
                "difficulty": "Medium",
                "tip": "Use the STAR method: Situation, Task, Action, Result.",
            })

        # 2. Skill-specific questions
        all_skills = list(set(jd_skills + matched + missing))
        for skill in all_skills:
            skill_lower = skill.lower()
            if skill_lower in SKILL_QUESTION_MAP:
                for q in SKILL_QUESTION_MAP[skill_lower][:2]:
                    is_gap = skill.lower() in [m.lower() for m in missing]
                    questions.append({
                        "question": q,
                        "category": f"Technical — {skill}",
                        "difficulty": "Hard" if is_gap else "Medium",
                        "tip": f"{'⚠️ Gap area — study this!' if is_gap else 'You have experience — share examples.'}",
                        "is_gap": is_gap,
                    })

        # 3. Domain-specific questions
        domain_key = self._map_domain(domain, job_title)
        if domain_key in QUESTION_BANK:
            for q in QUESTION_BANK[domain_key][:3]:
                questions.append({
                    "question": q,
                    "category": f"Domain — {domain_key.replace('domain_', '').title()}",
                    "difficulty": "Medium",
                    "tip": "Relate your answer to specific projects you've worked on.",
                })

        # 4. System design (for senior roles)
        title_lower = job_title.lower()
        if any(w in title_lower for w in ["senior", "lead", "principal", "staff", "architect"]):
            for q in QUESTION_BANK["system_design"][:2]:
                questions.append({
                    "question": q,
                    "category": "System Design",
                    "difficulty": "Hard",
                    "tip": "Think about scalability, reliability, and trade-offs.",
                })

        # 5. Coding (always 1-2)
        for q in QUESTION_BANK["coding"][:2]:
            questions.append({
                "question": q,
                "category": "Coding",
                "difficulty": "Medium",
                "tip": "Think aloud, discuss complexity, and test edge cases.",
            })

        # Deduplicate and limit
        seen = set()
        unique = []
        for q in questions:
            if q["question"] not in seen:
                seen.add(q["question"])
                unique.append(q)

        unique = unique[:max_questions]

        # Preparation tips
        tips = self._generate_tips(matched, missing, domain, job_title, company)
        focus_areas = self._identify_focus_areas(missing, domain)

        result = {
            "questions": unique,
            "preparation_tips": tips,
            "focus_areas": focus_areas,
            "total": len(unique),
            "gap_questions": sum(1 for q in unique if q.get("is_gap")),
        }

        logger.info(
            f"🎓 Predicted {result['total']} interview questions "
            f"({result['gap_questions']} gap areas)"
        )

        return result

    def _map_domain(self, domain: str, job_title: str) -> str:
        """Map domain/title to question bank key."""
        title_lower = job_title.lower()
        domain_lower = domain.lower()

        if any(w in title_lower for w in ["ml", "machine learning", "ai", "deep learning"]):
            return "domain_ml"
        elif any(w in title_lower for w in ["data scientist", "data analyst", "data engineer"]):
            return "domain_data"
        elif any(w in title_lower for w in ["backend", "fullstack", "software"]):
            return "domain_backend"
        elif "ml" in domain_lower or "ai" in domain_lower:
            return "domain_ml"
        elif "data" in domain_lower:
            return "domain_data"
        else:
            return "technical_general"

    def _generate_tips(self, matched, missing, domain, job_title, company) -> list[str]:
        """Generate preparation tips."""
        tips = [
            "📝 Research the company's tech stack and recent projects.",
            "🎯 Prepare 3-5 STAR stories for behavioral questions.",
            "💻 Practice coding on LeetCode/HackerRank (medium difficulty).",
        ]

        if missing:
            tips.append(f"⚠️ Study these gap skills: {', '.join(missing[:5])}")

        if matched:
            tips.append(f"✅ Highlight your experience with: {', '.join(matched[:5])}")

        if company:
            tips.append(f"🏢 Research {company}'s engineering blog and open-source projects.")

        if any(w in job_title.lower() for w in ["senior", "lead"]):
            tips.append("👥 Prepare examples of mentoring and technical leadership.")

        return tips

    def _identify_focus_areas(self, missing, domain) -> list[str]:
        """Identify key areas to focus on."""
        areas = []
        if missing:
            areas.append(f"Gap Skills: {', '.join(missing[:5])}")
        areas.append(f"Domain Knowledge: {domain}")
        areas.append("Coding: Practice medium-difficulty problems")
        areas.append("System Design: Review common architectures")
        return areas


# ─── Singleton ───────────────────────────────────────

_predictor = None


def get_predictor() -> InterviewPredictor:
    """Get singleton predictor instance."""
    global _predictor
    if _predictor is None:
        _predictor = InterviewPredictor()
    return _predictor


def predict_questions(
    jd_skills: list[str],
    matched_skills: list[str] | None = None,
    missing_skills: list[str] | None = None,
    domain: str = "general",
    job_title: str = "",
    company: str = "",
    max_questions: int = 15,
) -> dict:
    """Quick-use function for predicting interview questions."""
    return get_predictor().predict(
        jd_skills=jd_skills,
        matched_skills=matched_skills,
        missing_skills=missing_skills,
        domain=domain,
        job_title=job_title,
        company=company,
        max_questions=max_questions,
    )
