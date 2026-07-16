import logging
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base
from sqlalchemy.exc import OperationalError
from sqlalchemy.pool import StaticPool
from app.config import settings

logger = logging.getLogger("app.database")
logging.basicConfig(level=logging.INFO)

Base = declarative_base()

# Attempt to connect to PostgreSQL first
try:
    logger.info("Attempting to connect to PostgreSQL database...")
    engine = create_engine(
        settings.DATABASE_URL,
        pool_pre_ping=True,
        connect_args={"connect_timeout": 3}  # Fail fast to fall back quickly
    )
    # Test the connection
    with engine.connect() as conn:
        logger.info("Successfully connected to PostgreSQL database!")
except (OperationalError, Exception) as e:
    logger.warning(f"PostgreSQL connection failed: {e}. Falling back to SQLite database at {settings.SQLITE_URL}...")
    sqlite_connect_args = {"check_same_thread": False} if settings.SQLITE_URL.startswith("sqlite") else {}
    sqlite_engine_kwargs = {}

    if settings.SQLITE_URL.startswith("sqlite") and ":memory:" in settings.SQLITE_URL:
        sqlite_engine_kwargs["poolclass"] = StaticPool

    engine = create_engine(
        settings.SQLITE_URL,
        connect_args=sqlite_connect_args,
        **sqlite_engine_kwargs,
    )

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

def init_db():
    # Dynamic table creation
    Base.metadata.create_all(bind=engine)
    logger.info("Database schemas initialized.")
