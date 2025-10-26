from sqlmodel import SQLModel, create_engine, Session
from sqlalchemy.pool import StaticPool
from app.core.config import settings
import logging

logger = logging.getLogger(__name__)

# Database engine configuration
connect_args = {}
if "sqlite" in settings.database_url:
    connect_args = {
        "check_same_thread": False,
        "poolclass": StaticPool
    }

engine = create_engine(
    settings.database_url,
    connect_args=connect_args,
    echo=settings.debug  # Log SQL queries in debug mode
)


def create_db_and_tables():
    """Create database tables"""
    try:
        SQLModel.metadata.create_all(engine)
        logger.info("Database tables created successfully")
    except Exception as e:
        logger.error(f"Error creating database tables: {e}")
        raise


def get_session():
    """Get database session"""
    with Session(engine) as session:
        yield session


# Database dependency for FastAPI
def get_db_session():
    """Database session dependency for FastAPI routes"""
    return get_session()
