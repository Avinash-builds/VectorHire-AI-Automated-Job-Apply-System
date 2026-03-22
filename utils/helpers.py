"""
Common Utility Functions
Shared helpers used across the entire application.
"""

import time
import random
import functools
from datetime import datetime, timezone
from loguru import logger


def retry_with_backoff(
    max_retries: int = 3,
    base_delay: float = 1.0,
    max_delay: float = 60.0,
    exceptions: tuple = (Exception,),
):
    """
    Decorator: Retry function with exponential backoff.

    Usage:
        @retry_with_backoff(max_retries=3)
        def unstable_function():
            ...
    """
    def decorator(func):
        @functools.wraps(func)
        def wrapper(*args, **kwargs):
            for attempt in range(1, max_retries + 1):
                try:
                    return func(*args, **kwargs)
                except exceptions as e:
                    if attempt == max_retries:
                        logger.error(
                            f"❌ {func.__name__} failed after {max_retries} attempts: {e}"
                        )
                        raise
                    delay = min(base_delay * (2 ** (attempt - 1)), max_delay)
                    jitter = random.uniform(0, delay * 0.5)
                    total_delay = delay + jitter
                    logger.warning(
                        f"⚠️ {func.__name__} attempt {attempt}/{max_retries} failed: {e}. "
                        f"Retrying in {total_delay:.1f}s..."
                    )
                    time.sleep(total_delay)
        return wrapper
    return decorator


def random_delay(min_sec: float = 2.0, max_sec: float = 8.0):
    """Sleep for a random duration (anti-detection for scrapers)."""
    delay = random.uniform(min_sec, max_sec)
    logger.debug(f"⏳ Random delay: {delay:.1f}s")
    time.sleep(delay)


def now_utc() -> datetime:
    """Get current UTC timestamp."""
    return datetime.now(timezone.utc)


def truncate(text: str, max_length: int = 200) -> str:
    """Truncate text to max length with ellipsis."""
    if len(text) <= max_length:
        return text
    return text[: max_length - 3] + "..."


def clean_text(text: str) -> str:
    """Clean and normalize text (remove extra whitespace, etc)."""
    import re
    text = re.sub(r"\s+", " ", text)
    text = text.strip()
    return text


def format_score(score: float) -> str:
    """Format match score with emoji indicator."""
    if score >= 85:
        return f"🟢 {score:.0f}%"
    elif score >= 70:
        return f"🟡 {score:.0f}%"
    elif score >= 50:
        return f"🟠 {score:.0f}%"
    else:
        return f"🔴 {score:.0f}%"


def safe_filename(name: str) -> str:
    """Create safe filename from arbitrary string."""
    import re
    name = re.sub(r'[^\w\s-]', '', name)
    name = re.sub(r'[-\s]+', '_', name)
    return name.strip('_').lower()[:100]
