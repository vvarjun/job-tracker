"""CRUD endpoints for job applications, plus summary stats."""
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import func
from sqlalchemy.orm import Session

from .. import models, schemas
from ..database import get_db

router = APIRouter(prefix="/applications", tags=["applications"])


def _get_or_404(db: Session, app_id: int) -> models.Application:
    application = db.get(models.Application, app_id)
    if application is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, f"Application {app_id} not found")
    return application


def _check_resume_exists(db: Session, resume_id: Optional[int]) -> None:
    if resume_id is not None and db.get(models.Resume, resume_id) is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, f"Resume {resume_id} does not exist")


@router.post("", response_model=schemas.ApplicationOut, status_code=status.HTTP_201_CREATED)
def create_application(payload: schemas.ApplicationCreate, db: Session = Depends(get_db)):
    _check_resume_exists(db, payload.resume_id)
    data = payload.model_dump(exclude_none=True)  # let DB defaults fill applied_on etc.
    application = models.Application(**data)
    db.add(application)
    db.commit()
    db.refresh(application)
    return application


@router.get("", response_model=List[schemas.ApplicationOut])
def list_applications(
    status_filter: Optional[models.Status] = Query(None, alias="status"),
    company: Optional[str] = Query(None, description="Case-insensitive partial match"),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    query = db.query(models.Application)
    if status_filter:
        query = query.filter(models.Application.status == status_filter)
    if company:
        query = query.filter(models.Application.company.ilike(f"%{company}%"))
    return (
        query.order_by(models.Application.applied_on.desc(), models.Application.id.desc())
        .offset(offset)
        .limit(limit)
        .all()
    )


# Declared before "/{app_id}" so "stats" is not parsed as an id.
@router.get("/stats", response_model=schemas.Stats)
def application_stats(db: Session = Depends(get_db)):
    rows = (
        db.query(models.Application.status, func.count(models.Application.id))
        .group_by(models.Application.status)
        .all()
    )
    by_status = {s.value: 0 for s in models.Status}
    for status_value, count in rows:
        by_status[status_value.value] = count

    total = sum(by_status.values())
    no_reply = by_status["applied"] + by_status["withdrawn"]
    replied = total - no_reply
    rate = round(replied / (total - by_status["withdrawn"]), 3) if total - by_status["withdrawn"] else 0.0
    return schemas.Stats(total=total, by_status=by_status, response_rate=rate)


@router.get("/{app_id}", response_model=schemas.ApplicationOut)
def get_application(app_id: int, db: Session = Depends(get_db)):
    return _get_or_404(db, app_id)


@router.patch("/{app_id}", response_model=schemas.ApplicationOut)
def update_application(
    app_id: int, payload: schemas.ApplicationUpdate, db: Session = Depends(get_db)
):
    application = _get_or_404(db, app_id)
    changes = payload.model_dump(exclude_unset=True)  # only fields the client sent
    if "resume_id" in changes:
        _check_resume_exists(db, changes["resume_id"])
    for field, value in changes.items():
        setattr(application, field, value)
    db.commit()
    db.refresh(application)
    return application


@router.delete("/{app_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_application(app_id: int, db: Session = Depends(get_db)):
    db.delete(_get_or_404(db, app_id))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
