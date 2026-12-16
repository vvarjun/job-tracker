"""Upload, list, download and delete resume versions."""
import os
import uuid
from pathlib import Path
from typing import List

from fastapi import APIRouter, Depends, File, Form, HTTPException, Response, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import func
from sqlalchemy.orm import Session

from .. import models, schemas
from ..database import get_db

router = APIRouter(prefix="/resumes", tags=["resumes"])

UPLOAD_DIR = Path(os.getenv("UPLOAD_DIR", "uploads"))
MAX_BYTES = 5 * 1024 * 1024  # 5 MB
ALLOWED = {
    ".pdf": "application/pdf",
    ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}


def _to_out(resume: models.Resume, times_used: int) -> schemas.ResumeOut:
    out = schemas.ResumeOut.model_validate(resume)
    out.times_used = times_used
    return out


@router.post("", response_model=schemas.ResumeOut, status_code=status.HTTP_201_CREATED)
async def upload_resume(
    label: str = Form(..., min_length=1, max_length=100),
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    ext = Path(file.filename or "").suffix.lower()
    if ext not in ALLOWED:
        raise HTTPException(
            status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "Only .pdf and .docx files are allowed"
        )

    # Read one byte past the limit, so a huge upload is rejected without loading all of it.
    content = await file.read(MAX_BYTES + 1)
    if len(content) > MAX_BYTES:
        raise HTTPException(413, "File is larger than 5 MB")
    if not content:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "File is empty")

    # Never trust the client's filename for the path on disk (path traversal, clashes).
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    stored_path = UPLOAD_DIR / f"{uuid.uuid4().hex}{ext}"
    stored_path.write_bytes(content)

    resume = models.Resume(
        label=label,
        original_filename=Path(file.filename).name,
        stored_path=str(stored_path),
        content_type=ALLOWED[ext],
        size_bytes=len(content),
    )
    db.add(resume)
    db.commit()
    db.refresh(resume)
    return _to_out(resume, 0)


@router.get("", response_model=List[schemas.ResumeOut])
def list_resumes(db: Session = Depends(get_db)):
    # One query with a LEFT JOIN + COUNT, instead of one count query per resume (N+1).
    rows = (
        db.query(models.Resume, func.count(models.Application.id))
        .outerjoin(models.Application)
        .group_by(models.Resume.id)
        .order_by(models.Resume.uploaded_at.desc())
        .all()
    )
    return [_to_out(resume, count) for resume, count in rows]


@router.get("/{resume_id}/download")
def download_resume(resume_id: int, db: Session = Depends(get_db)):
    resume = db.get(models.Resume, resume_id)
    if resume is None or not Path(resume.stored_path).exists():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Resume not found")
    return FileResponse(
        resume.stored_path, media_type=resume.content_type, filename=resume.original_filename
    )


@router.delete("/{resume_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_resume(resume_id: int, db: Session = Depends(get_db)):
    resume = db.get(models.Resume, resume_id)
    if resume is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Resume not found")
    path = Path(resume.stored_path)
    db.delete(resume)  # applications keep existing; their resume_id becomes NULL
    db.commit()
    path.unlink(missing_ok=True)  # delete the file only after the DB commit succeeds
    return Response(status_code=status.HTTP_204_NO_CONTENT)
