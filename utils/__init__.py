"""
Centralized Logging System
Uses Loguru for structured, rotated logging with console + file output.
"""

import sys
from pathlib import Path
from loguru import logger

from config.settings import settings


def setup_logger():
    """Configure the application logger."""
    # Remove default handler
    logger.remove()

    # Console handler — colorful, human readable
    logger.add(
        sys.stderr,
        level="DEBUG" if settings.api.debug else "INFO",
        format=(
            "<green>{time:YYYY-MM-DD HH:mm:ss}</green> | "
            "<level>{level: <8}</level> | "
            "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> | "
            "<level>{message}</level>"
        ),
        colorize=True,
    )

    # File handler — JSON-structured, rotated
    log_file = settings.logs_dir / "app_{time:YYYY-MM-DD}.log"
    logger.add(
        str(log_file),
        level="DEBUG",
        format="{time:YYYY-MM-DD HH:mm:ss} | {level: <8} | {name}:{function}:{line} | {message}",
        rotation="10 MB",
        retention="30 days",
        compression="gz",
        enqueue=True,  # Thread-safe
    )

    # Error-only file (for quick debugging)
    error_file = settings.logs_dir / "errors_{time:YYYY-MM-DD}.log"
    logger.add(
        str(error_file),
        level="ERROR",
        format="{time:YYYY-MM-DD HH:mm:ss} | {level} | {name}:{function}:{line} | {message}\n{exception}",
        rotation="5 MB",
        retention="60 days",
        compression="gz",
        enqueue=True,
    )

    logger.info("🚀 Logger initialized")
    return logger


# Initialize on import
setup_logger()
