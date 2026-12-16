"""Database setup: engine, session factory and the get_db dependency."""
import os

from sqlalchemy import create_engine, event
from sqlalchemy.orm import declarative_base, sessionmaker

# SQLite by default; set DATABASE_URL to use PostgreSQL/MySQL instead,
# e.g. postgresql://user:pass@localhost/jobtracker
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./job_tracker.db")

# check_same_thread is a SQLite-only option: FastAPI may use the
# connection from a different thread than the one that created it.
connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}

engine = create_engine(DATABASE_URL, connect_args=connect_args)

if DATABASE_URL.startswith("sqlite"):
    # SQLite ignores foreign keys (and ON DELETE rules) unless this is turned on per connection.
    @event.listens_for(engine, "connect")
    def _enable_sqlite_fks(dbapi_conn, _):
        dbapi_conn.execute("PRAGMA foreign_keys=ON")

SessionLocal = sessionmaker(bind=engine, autoflush=False)
Base = declarative_base()


def get_db():
    """One session per request, always closed afterwards (like a request-scoped bean)."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
