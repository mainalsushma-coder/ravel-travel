
import os
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

# Load environment variables
load_dotenv()

# Get database details
DB_USER = os.getenv("DB_USER")
DB_PASSWORD = os.getenv("DB_PASSWORD")
DB_HOST = os.getenv("DB_HOST")
DB_PORT = os.getenv("DB_PORT")
DB_NAME = os.getenv("DB_NAME")


def _database_url_from_environment(environ=None):
    """Use an explicit database URL, with the legacy component settings as fallback."""
    environ = os.environ if environ is None else environ
    database_url = environ.get("DATABASE_URL")
    if database_url:
        # Render may expose PostgreSQL URLs without SQLAlchemy's driver name.
        if database_url.startswith("postgres://"):
            database_url = "postgresql://" + database_url.removeprefix("postgres://")
        return database_url

    names = ("DB_USER", "DB_PASSWORD", "DB_HOST", "DB_PORT", "DB_NAME")
    missing = [name for name in names if not environ.get(name)]
    if missing:
        raise RuntimeError(
            "Database configuration is incomplete; set DATABASE_URL or: "
            + ", ".join(missing)
        )

    return (
        f"postgresql+psycopg2://{environ['DB_USER']}:{environ['DB_PASSWORD']}@"
        f"{environ['DB_HOST']}:{environ['DB_PORT']}/{environ['DB_NAME']}"
    )


DATABASE_URL = _database_url_from_environment()

# Create database engine
engine = create_engine(DATABASE_URL, pool_pre_ping=True)

# Create database sessions
SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
)

# Base class for database models
Base = declarative_base()
def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
