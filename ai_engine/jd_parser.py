"""
Job Description Parser & Analyzer
Extracts skills, tools, keywords, and requirements from job descriptions
using spaCy NLP + KeyBERT keyword extraction.

✅ Zero API cost — everything runs locally.
"""

import re
from typing import Any
from loguru import logger

spacy = None
KeyBERT = None

try:
    import spacy
    from keybert import KeyBERT
except Exception as e:
    logger.warning(f"NLP library not available: {e}. Using fallback mode.")


# ─── Predefined Skill Taxonomy ────────────────────────
# This helps the parser recognize known tech skills even
# when spaCy doesn't catch them as entities.

TECH_SKILLS = {
    # Programming Languages
    "python", "java", "javascript", "typescript", "c++", "c#", "go", "rust",
    "ruby", "php", "swift", "kotlin", "scala", "r", "matlab", "julia",
    "sql", "nosql", "bash", "shell", "html", "css",

    # AI / ML
    "machine learning", "deep learning", "nlp", "natural language processing",
    "computer vision", "reinforcement learning", "generative ai", "llm",
    "large language models", "neural networks", "cnn", "rnn", "lstm",
    "transformer", "transformers", "gpt", "bert", "attention mechanism",
    "transfer learning", "fine-tuning", "prompt engineering", "rag",
    "retrieval augmented generation",

    # Frameworks & Libraries
    "tensorflow", "pytorch", "keras", "scikit-learn", "sklearn",
    "pandas", "numpy", "scipy", "matplotlib", "seaborn", "plotly",
    "opencv", "spacy", "nltk", "hugging face", "huggingface",
    "langchain", "llamaindex", "fastapi", "flask", "django",
    "react", "nextjs", "angular", "vue", "streamlit", "gradio",
    "spark", "pyspark", "hadoop", "airflow", "mlflow", "dvc",
    "wandb", "weights and biases",

    # Cloud & DevOps
    "aws", "azure", "gcp", "google cloud", "docker", "kubernetes",
    "ci/cd", "jenkins", "github actions", "terraform", "ansible",
    "linux", "unix", "git", "github", "gitlab",

    # Databases
    "postgresql", "mysql", "mongodb", "redis", "elasticsearch",
    "cassandra", "dynamodb", "firebase", "sqlite", "neo4j",
    "pinecone", "weaviate", "chromadb", "faiss", "milvus",

    # Data Engineering
    "etl", "data pipeline", "data warehouse", "data lake",
    "snowflake", "bigquery", "redshift", "kafka", "rabbitmq",

    # Tools & Platforms
    "jupyter", "colab", "vs code", "postman", "jira", "confluence",
    "tableau", "power bi", "excel", "sagemaker", "vertex ai",
    "databricks", "datadog", "grafana",

    # Concepts
    "api", "rest", "graphql", "microservices", "agile", "scrum",
    "data structures", "algorithms", "oop", "design patterns",
    "system design", "distributed systems", "cloud computing",
    "data analysis", "data science", "statistics", "probability",
    "a/b testing", "feature engineering", "model deployment",
    "model optimization", "tensorrt", "onnx", "quantization",
}

# Experience level patterns
EXPERIENCE_PATTERNS = [
    r"(\d+)\s*[-–to]+\s*(\d+)\s*years?",       # 2-4 years
    r"(\d+)\+?\s*years?\s+(?:of\s+)?experience", # 3+ years experience
    r"minimum\s+(\d+)\s*years?",                  # minimum 3 years
    r"at\s+least\s+(\d+)\s*years?",               # at least 2 years
    r"experience\s*:\s*(\d+)",                     # experience: 3
]

# Education patterns
EDUCATION_PATTERNS = [
    r"(?:b\.?tech|bachelor|b\.?s\.?|b\.?e\.?)",
    r"(?:m\.?tech|master|m\.?s\.?|m\.?e\.?|mba)",
    r"(?:ph\.?d|doctorate)",
    r"(?:diploma|certification|certificate)",
]


class JDParser:
    """
    Parse job descriptions to extract structured information.
    Uses spaCy for NLP + KeyBERT for keyword extraction.
    """

    def __init__(self):
        """Initialize NLP models (loaded once, reused)."""
        self.nlp = None
        self.kw_model = None

        try:
            if spacy is not None:
                self.nlp = spacy.load("en_core_web_sm")
                logger.info("✅ spaCy model loaded: en_core_web_sm")
        except Exception as e:
            logger.warning(f"⚠️ spaCy not available: {e}")
            self.nlp = None

        try:
            if KeyBERT is not None:
                self.kw_model = KeyBERT()
                logger.info("✅ KeyBERT model loaded")
        except Exception as e:
            logger.warning(f"⚠️ KeyBERT failed to load: {e}")
            self.kw_model = None

    def parse(self, jd_text: str) -> dict[str, Any]:
        """
        Main parser: extract everything from a job description.

        Args:
            jd_text: Raw job description text

        Returns:
            Structured dict with skills, experience, keywords, etc.
        """
        if not jd_text or len(jd_text.strip()) < 20:
            logger.warning("⚠️ JD text is too short or empty")
            return self._empty_result()

        # Clean the text
        clean = self._clean_text(jd_text)

        result = {
            "skills": self._extract_skills(clean),
            "tools": self._extract_tools(clean),
            "experience": self._extract_experience(clean),
            "education": self._extract_education(clean),
            "keywords": self._extract_keywords(clean),
            "responsibilities": self._extract_responsibilities(clean),
            "job_type": self._detect_job_type(clean),
            "domain": self._detect_domain(clean),
            "raw_length": len(jd_text),
        }

        # Merge skills + tools for a comprehensive list
        all_technical = list(set(result["skills"] + result["tools"]))
        result["all_technical_terms"] = sorted(all_technical)

        logger.info(
            f"📋 JD parsed: {len(result['skills'])} skills, "
            f"{len(result['tools'])} tools, "
            f"{len(result['keywords'])} keywords"
        )

        return result

    def _clean_text(self, text: str) -> str:
        """Normalize text for processing."""
        text = text.lower()
        text = re.sub(r'<[^>]+>', ' ', text)      # Remove HTML tags
        text = re.sub(r'https?://\S+', '', text)   # Remove URLs
        text = re.sub(r'[^\w\s/+#.-]', ' ', text)  # Keep tech chars
        text = re.sub(r'\s+', ' ', text)            # Collapse whitespace
        return text.strip()

    def _extract_skills(self, text: str) -> list[str]:
        """Extract technical skills using taxonomy matching."""
        found = []
        text_lower = text.lower()

        for skill in TECH_SKILLS:
            # Use word boundary check to avoid partial matches
            # e.g., "r" shouldn't match inside "research"
            if len(skill) <= 2:
                # Short skills need word boundary
                pattern = r'\b' + re.escape(skill) + r'\b'
                if re.search(pattern, text_lower):
                    found.append(skill)
            else:
                if skill in text_lower:
                    found.append(skill)

        return sorted(set(found))

    def _extract_tools(self, text: str) -> list[str]:
        """Extract tools/platforms using NLP + pattern matching."""
        tools = []

        if self.nlp:
            doc = self.nlp(text[:10000])  # Limit to prevent slowdown

            # Extract organizations and products (often tools/platforms)
            for ent in doc.ents:
                if ent.label_ in ("ORG", "PRODUCT"):
                    tool = ent.text.strip().lower()
                    if len(tool) > 1 and tool in TECH_SKILLS:
                        tools.append(tool)

        return sorted(set(tools))

    def _extract_experience(self, text: str) -> dict[str, Any]:
        """Extract experience requirements."""
        experience = {
            "years_min": None,
            "years_max": None,
            "level": "not_specified",
            "raw_match": "",
        }

        for pattern in EXPERIENCE_PATTERNS:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                groups = match.groups()
                experience["raw_match"] = match.group(0)

                if len(groups) == 2:
                    experience["years_min"] = int(groups[0])
                    experience["years_max"] = int(groups[1])
                elif len(groups) == 1:
                    experience["years_min"] = int(groups[0])
                    experience["years_max"] = int(groups[0]) + 2

                break

        # Detect level
        level_keywords = {
            "intern": ["intern", "internship", "trainee", "fresher"],
            "junior": ["junior", "entry level", "entry-level", "0-2 years", "1-2 years"],
            "mid": ["mid level", "mid-level", "2-5 years", "3-5 years"],
            "senior": ["senior", "lead", "5+ years", "8+ years", "principal"],
            "manager": ["manager", "director", "head of", "vp"],
        }

        for level, keywords in level_keywords.items():
            if any(kw in text for kw in keywords):
                experience["level"] = level
                break

        return experience

    def _extract_education(self, text: str) -> list[str]:
        """Extract education requirements."""
        found = []
        for pattern in EDUCATION_PATTERNS:
            if re.search(pattern, text, re.IGNORECASE):
                match_text = re.search(pattern, text, re.IGNORECASE).group(0)
                found.append(match_text)
        return found

    def _extract_keywords(self, text: str) -> list[str]:
        """Extract important keywords using KeyBERT."""
        if not self.kw_model:
            return self._fallback_keywords(text)

        try:
            keywords = self.kw_model.extract_keywords(
                text,
                keyphrase_ngram_range=(1, 3),
                stop_words="english",
                top_n=20,
                use_maxsum=True,
                nr_candidates=30,
            )
            return [kw[0] for kw in keywords if kw[1] > 0.2]
        except Exception as e:
            logger.warning(f"KeyBERT extraction failed: {e}")
            return self._fallback_keywords(text)

    def _fallback_keywords(self, text: str) -> list[str]:
        """Fallback keyword extraction when KeyBERT unavailable."""
        # Use spaCy noun chunks
        if self.nlp:
            doc = self.nlp(text[:5000])
            chunks = [chunk.text.strip() for chunk in doc.noun_chunks]
            # Filter out very common/generic chunks
            filtered = [
                c for c in chunks
                if len(c) > 3 and c not in {"the job", "we are", "you will", "the team"}
            ]
            return sorted(set(filtered))[:20]
        return []

    def _extract_responsibilities(self, text: str) -> list[str]:
        """Extract job responsibilities/requirements as bullet points."""
        responsibilities = []

        # Split by common delimiters
        lines = re.split(r'[•●■◆\-\*]|\n', text)

        for line in lines:
            line = line.strip()
            # Filter: reasonable length, starts with verb-like patterns
            if 15 < len(line) < 300:
                # Check if it reads like a requirement/responsibility
                action_starts = [
                    "develop", "build", "design", "implement", "create",
                    "manage", "lead", "collaborate", "work with", "experience",
                    "strong", "proficient", "knowledge", "ability", "hands-on",
                    "responsible for", "you will", "must have", "should have",
                ]
                if any(line.lower().startswith(start) for start in action_starts):
                    responsibilities.append(line)

        return responsibilities[:15]  # Cap at 15

    def _detect_job_type(self, text: str) -> str:
        """Detect job type (full-time, part-time, intern, etc)."""
        type_map = {
            "internship": ["intern", "internship"],
            "full-time": ["full time", "full-time", "permanent"],
            "part-time": ["part time", "part-time"],
            "contract": ["contract", "freelance", "temporary"],
            "remote": ["remote", "work from home", "wfh"],
        }
        detected = []
        for job_type, keywords in type_map.items():
            if any(kw in text for kw in keywords):
                detected.append(job_type)
        return ", ".join(detected) if detected else "not_specified"

    def _detect_domain(self, text: str) -> str:
        """Detect industry domain."""
        domains = {
            "ai_ml": ["artificial intelligence", "machine learning", "deep learning", "ai/ml"],
            "data_science": ["data science", "data analyst", "analytics"],
            "web_dev": ["web development", "frontend", "backend", "full stack"],
            "mobile": ["mobile", "android", "ios", "flutter", "react native"],
            "devops": ["devops", "sre", "infrastructure", "platform engineering"],
            "cybersecurity": ["security", "cybersecurity", "penetration testing"],
            "fintech": ["fintech", "banking", "financial", "trading"],
            "healthcare": ["healthcare", "medical", "clinical", "biotech"],
        }
        for domain, keywords in domains.items():
            if any(kw in text for kw in keywords):
                return domain
        return "general"

    def _empty_result(self) -> dict[str, Any]:
        """Return empty structured result."""
        return {
            "skills": [],
            "tools": [],
            "experience": {"years_min": None, "years_max": None, "level": "unknown", "raw_match": ""},
            "education": [],
            "keywords": [],
            "responsibilities": [],
            "job_type": "unknown",
            "domain": "unknown",
            "all_technical_terms": [],
            "raw_length": 0,
        }


# ─── Module-level instance (singleton pattern) ────────
_parser = None


def get_parser() -> JDParser:
    """Get or create the JD parser instance (lazy singleton)."""
    global _parser
    if _parser is None:
        _parser = JDParser()
    return _parser


def parse_jd(jd_text: str) -> dict[str, Any]:
    """Convenience function: parse a job description."""
    return get_parser().parse(jd_text)
