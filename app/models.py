"""Database tables (SQLAlchemy ORM models, the Python equivalent of JPA entities)."""
import enum
from datetime import date, datetime

from sqlalchemy import Column, Date, DateTime, Enum, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship

from .database import Base


class Status(str, enum.Enum):
    APPLIED = "applied"
    ASSESSMENT = "assessment"
    INTERVIEW = "interview"
    OFFER = "offer"
    REJECTED = "rejected"
    WITHDRAWN = "withdrawn"


class Resume(Base):
    __tablename__ = "resumes"

    id = Column(Integer, primary_key=True)
    label = Column(String(100), nullable=False)        # e.g. "Backend - Dec"
    original_filename = Column(String(255), nullable=False)
    stored_path = Column(String(500), nullable=False)  # where the file lives on disk
    content_type = Column(String(100), nullable=False)
    size_bytes = Column(Integer, nullable=False)
    uploaded_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    applications = relationship("Application", back_populates="resume")


class Application(Base):
    __tablename__ = "applications"

    id = Column(Integer, primary_key=True)
    company = Column(String(150), nullable=False, index=True)
    role = Column(String(150), nullable=False)
    job_url = Column(String(500))
    location = Column(String(150))
    status = Column(Enum(Status), default=Status.APPLIED, nullable=False, index=True)
    applied_on = Column(Date, default=date.today, nullable=False)
    notes = Column(Text)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Which resume version was sent. SET NULL: deleting a resume keeps the application.
    resume_id = Column(Integer, ForeignKey("resumes.id", ondelete="SET NULL"))
    resume = relationship("Resume", back_populates="applications")

    email_events = relationship(
        "EmailEvent", back_populates="application", cascade="all, delete-orphan"
    )


class EmailEvent(Base):
    """An email that was read during a sync and matched to an application."""

    __tablename__ = "email_events"

    id = Column(Integer, primary_key=True)
    message_id = Column(String(500), unique=True, nullable=False)  # makes sync idempotent
    sender = Column(String(300))
    subject = Column(String(500))
    received_at = Column(DateTime)
    detected_status = Column(Enum(Status))
    application_id = Column(Integer, ForeignKey("applications.id", ondelete="CASCADE"))

    application = relationship("Application", back_populates="email_events")
