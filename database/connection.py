"""
Database Connection Manager
Handles SQLAlchemy engine, sessions, and connection pooling.
"""

from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker, Session
from loguru import logger

from config.settings import settings


# Create engine with connection pooling
engine = create_engine(
    settings.db.url,
    echo=settings.db.echo,
    pool_pre_ping=True,  # Verify connections before use
    connect_args={"check_same_thread": False}  # SQLite needs this
    if "sqlite" in settings.db.url
    else {},
)

# Session factory
SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine,
)


def get_db() -> Session:
    """
    Get database session (dependency injection for FastAPI).
    Usage:
        with get_db() as db:
            db.query(...)
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_session() -> Session:
    """Get a simple database session (for non-FastAPI use)."""
    return SessionLocal()


def init_db():
    """
    Initialize database — create all tables.
    Call this once on startup.
    """
    from database.models import Base

    Base.metadata.create_all(bind=engine)
    logger.info(f"✅ Database initialized: {settings.db.url}")


def drop_db():
    """⚠️ Drop all tables — USE WITH CAUTION."""
    from database.models import Base

    Base.metadata.drop_all(bind=engine)
    logger.warning("⚠️ All database tables dropped!")


# Enable SQLite WAL mode for better concurrent performance
if "sqlite" in settings.db.url:
    @event.listens_for(engine, "connect")
    def set_sqlite_pragma(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()
