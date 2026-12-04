# Database connection (SQLAlchemy). Payment service has its own database.
import os

from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker

# SQLite for local runs; in Docker this is a PostgreSQL URL from the environment.
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./payments.db")

# check_same_thread is a SQLite-only option, so use it only for SQLite.
connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}

engine = create_engine(DATABASE_URL, connect_args=connect_args)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
