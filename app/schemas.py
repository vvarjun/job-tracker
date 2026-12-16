"""Request/response shapes (Pydantic models, the Python equivalent of DTOs with @Valid)."""
from datetime import date, datetime
from typing import Dict, List, Optional

from pydantic import BaseModel, ConfigDict, Field

from .models import Status


class ResumeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)  # build from an ORM object

    id: int
    label: str
    original_filename: str
    content_type: str
    size_bytes: int
    uploaded_at: datetime
    times_used: int = 0


class ApplicationCreate(BaseModel):
    company: str = Field(min_length=1, max_length=150)
    role: str = Field(min_length=1, max_length=150)
    job_url: Optional[str] = None
    location: Optional[str] = None
    status: Status = Status.APPLIED
    applied_on: Optional[date] = None
    notes: Optional[str] = None
    resume_id: Optional[int] = None


class ApplicationUpdate(BaseModel):
    """Every field optional: PATCH only changes what is sent."""

    company: Optional[str] = Field(default=None, min_length=1, max_length=150)
    role: Optional[str] = Field(default=None, min_length=1, max_length=150)
    job_url: Optional[str] = None
    location: Optional[str] = None
    status: Optional[Status] = None
    applied_on: Optional[date] = None
    notes: Optional[str] = None
    resume_id: Optional[int] = None


class ApplicationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    company: str
    role: str
    job_url: Optional[str]
    location: Optional[str]
    status: Status
    applied_on: date
    notes: Optional[str]
    updated_at: Optional[datetime]
    resume_id: Optional[int]


class Stats(BaseModel):
    total: int
    by_status: Dict[str, int]
    response_rate: float  # share of applications that got any reply past "applied"


class EmailEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    sender: Optional[str]
    subject: Optional[str]
    received_at: Optional[datetime]
    detected_status: Optional[Status]
    application_id: Optional[int]


class SyncResult(BaseModel):
    emails_checked: int
    matched: int
    status_updates: int
    events: List[EmailEventOut]
