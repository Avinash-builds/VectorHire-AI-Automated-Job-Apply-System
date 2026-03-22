"""
Centralized Configuration Manager
Loads all settings from .env and provides defaults.
"""

import os
from pathlib import Path
from dotenv import load_dotenv
from pydantic_settings import BaseSettings
from pydantic import Field

# Load .env from config directory
ENV_PATH = Path(__file__).parent / ".env"
load_dotenv(dotenv_path=ENV_PATH)

# Project root directory
PROJECT_ROOT = Path(__file__).parent.parent


class DatabaseSettings(BaseSettings):
    """Database configuration."""
    url: str = Field(
        default=f"sqlite:///{PROJECT_ROOT / 'data' / 'jobs.db'}",
        alias="DATABASE_URL"
    )
    echo: bool = Field(default=False, alias="DB_ECHO")


class LLMSettings(BaseSettings):
    """LLM API configuration."""
    openai_api_key: str = Field(default="", alias="OPENAI_API_KEY")
    openai_model: str = Field(default="gpt-4o-mini", alias="OPENAI_MODEL")
    ollama_model: str = Field(default="llama3", alias="OLLAMA_MODEL")
    ollama_base_url: str = Field(
        default="http://localhost:11434", alias="OLLAMA_BASE_URL"
    )
    use_local_llm: bool = Field(default=True, alias="USE_LOCAL_LLM")
    max_tokens: int = Field(default=1000, alias="LLM_MAX_TOKENS")
    temperature: float = Field(default=0.7, alias="LLM_TEMPERATURE")


class ScraperSettings(BaseSettings):
    """Web scraping configuration."""
    headless: bool = Field(default=False, alias="SCRAPER_HEADLESS")
    min_delay: float = Field(default=2.0, alias="SCRAPER_MIN_DELAY")
    max_delay: float = Field(default=8.0, alias="SCRAPER_MAX_DELAY")
    max_retries: int = Field(default=3, alias="SCRAPER_MAX_RETRIES")
    timeout: int = Field(default=30000, alias="SCRAPER_TIMEOUT_MS")
    max_jobs_per_search: int = Field(
        default=50, alias="SCRAPER_MAX_JOBS_PER_SEARCH"
    )


class AutoApplySettings(BaseSettings):
    """Auto-apply bot configuration."""
    daily_limit: int = Field(default=20, alias="AUTO_APPLY_DAILY_LIMIT")
    min_match_score: float = Field(
        default=70.0, alias="AUTO_APPLY_MIN_SCORE"
    )
    cooldown_seconds: int = Field(
        default=15, alias="AUTO_APPLY_COOLDOWN"
    )
    dry_run: bool = Field(default=True, alias="AUTO_APPLY_DRY_RUN")
    screenshot_on_error: bool = Field(
        default=True, alias="AUTO_APPLY_SCREENSHOT"
    )


class UserCredentials(BaseSettings):
    """Job portal credentials."""
    naukri_email: str = Field(default="", alias="NAUKRI_EMAIL")
    naukri_password: str = Field(default="", alias="NAUKRI_PASSWORD")
    linkedin_email: str = Field(default="", alias="LINKEDIN_EMAIL")
    linkedin_password: str = Field(default="", alias="LINKEDIN_PASSWORD")
    indeed_email: str = Field(default="", alias="INDEED_EMAIL")
    indeed_password: str = Field(default="", alias="INDEED_PASSWORD")


class TelegramSettings(BaseSettings):
    """Telegram bot configuration."""
    bot_token: str = Field(default="", alias="TELEGRAM_BOT_TOKEN")
    chat_id: str = Field(default="", alias="TELEGRAM_CHAT_ID")


class APISettings(BaseSettings):
    """FastAPI server configuration."""
    host: str = Field(default="127.0.0.1", alias="API_HOST")
    port: int = Field(default=8000, alias="API_PORT")
    api_key: str = Field(default="dev-api-key-change-me", alias="API_KEY")
    debug: bool = Field(default=True, alias="API_DEBUG")


class Settings:
    """Master settings container — single access point for all config."""

    def __init__(self):
        self.db = DatabaseSettings()
        self.llm = LLMSettings()
        self.scraper = ScraperSettings()
        self.auto_apply = AutoApplySettings()
        self.credentials = UserCredentials()
        self.telegram = TelegramSettings()
        self.api = APISettings()

        # Paths
        self.project_root = PROJECT_ROOT
        self.data_dir = PROJECT_ROOT / "data"
        self.output_dir = PROJECT_ROOT / "output"
        self.resumes_dir = self.output_dir / "resumes"
        self.cover_letters_dir = self.output_dir / "cover_letters"
        self.logs_dir = PROJECT_ROOT / "logs"
        self.templates_dir = PROJECT_ROOT / "templates"
        self.screenshots_dir = PROJECT_ROOT / "screenshots"

        # Ensure directories exist
        for dir_path in [
            self.data_dir,
            self.output_dir,
            self.resumes_dir,
            self.cover_letters_dir,
            self.logs_dir,
            self.screenshots_dir,
        ]:
            dir_path.mkdir(parents=True, exist_ok=True)

    def __repr__(self):
        return (
            f"Settings(\n"
            f"  db_url={self.db.url}\n"
            f"  llm_local={self.llm.use_local_llm}\n"
            f"  scraper_headless={self.scraper.headless}\n"
            f"  auto_apply_dry_run={self.auto_apply.dry_run}\n"
            f"  daily_limit={self.auto_apply.daily_limit}\n"
            f")"
        )


# Singleton instance — import this everywhere
settings = Settings()
