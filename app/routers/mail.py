"""Sync recent emails and update application statuses automatically."""
from datetime import datetime
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from .. import models, schemas
from ..database import get_db
from ..services.email_parser import classify, match_company, should_update
from ..services.mail_client import MailConfigError, MailFetchError, get_mail_client

router = APIRouter(prefix="/mail", tags=["mail"])


def get_client():
    """Dependency that returns the mail client. Tests override it with a fake."""
    try:
        return get_mail_client()
    except MailConfigError as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, str(exc))


@router.post("/sync", response_model=schemas.SyncResult)
def sync_mail(
    days: int = Query(14, ge=1, le=90, description="How many days back to read"),
    db: Session = Depends(get_db),
    client=Depends(get_client),
):
    try:
        messages = client.fetch_recent(days)
    except MailFetchError as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, str(exc))

    applications = db.query(models.Application).all()
    already_seen = {mid for (mid,) in db.query(models.EmailEvent.message_id).all()}

    new_events, status_updates = [], 0
    # Oldest first, so a later email (e.g. rejection) wins over an earlier one.
    for msg in sorted(messages, key=lambda m: m.received_at or datetime.min):
        if msg.message_id in already_seen:
            continue  # idempotent: syncing twice doesn't duplicate anything
        detected = classify(msg.subject, msg.body)
        if detected is None:
            continue
        application = match_company(msg.sender, msg.subject, msg.body, applications)
        if application is None:
            continue

        event = models.EmailEvent(
            message_id=msg.message_id,
            sender=msg.sender[:300],
            subject=msg.subject[:500],
            received_at=msg.received_at,
            detected_status=detected,
            application=application,
        )
        db.add(event)
        new_events.append(event)
        already_seen.add(msg.message_id)

        if should_update(application.status, detected):
            application.status = detected
            status_updates += 1

    db.commit()  # one transaction for the whole sync
    for event in new_events:
        db.refresh(event)

    return schemas.SyncResult(
        emails_checked=len(messages),
        matched=len(new_events),
        status_updates=status_updates,
        events=[schemas.EmailEventOut.model_validate(e) for e in new_events],
    )


@router.get("/events", response_model=List[schemas.EmailEventOut])
def list_events(application_id: Optional[int] = Query(None), db: Session = Depends(get_db)):
    query = db.query(models.EmailEvent)
    if application_id is not None:
        query = query.filter(models.EmailEvent.application_id == application_id)
    return query.order_by(models.EmailEvent.received_at.desc()).all()
