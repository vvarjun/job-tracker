"""Django models for the tables that SQLAlchemy owns (app/models.py).

managed = False means Django never creates, alters or drops these tables:
SQLAlchemy is the single owner of the schema. Django only reads and writes rows.
Keep these fields in step with app/models.py.
"""
from django.db import models


class Status(models.TextChoices):
    # SQLAlchemy stores the enum *name* (e.g. "INTERVIEW"), so that is the DB value here.
    APPLIED = "APPLIED", "Applied"
    ASSESSMENT = "ASSESSMENT", "Assessment"
    INTERVIEW = "INTERVIEW", "Interview"
    OFFER = "OFFER", "Offer"
    REJECTED = "REJECTED", "Rejected"
    WITHDRAWN = "WITHDRAWN", "Withdrawn"


class Resume(models.Model):
    label = models.CharField(max_length=100)
    original_filename = models.CharField(max_length=255)
    stored_path = models.CharField(max_length=500)
    content_type = models.CharField(max_length=100)
    size_bytes = models.IntegerField()
    uploaded_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = "resumes"
        ordering = ["-uploaded_at"]

    def __str__(self):
        return f"{self.label} ({self.original_filename})"


class Application(models.Model):
    company = models.CharField(max_length=150)
    role = models.CharField(max_length=150)
    job_url = models.CharField(max_length=500, blank=True, null=True)
    location = models.CharField(max_length=150, blank=True, null=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.APPLIED)
    applied_on = models.DateField()
    notes = models.TextField(blank=True, null=True)
    updated_at = models.DateTimeField(blank=True, null=True, auto_now=True)
    resume = models.ForeignKey(
        Resume, on_delete=models.SET_NULL, null=True, blank=True,
        db_column="resume_id", related_name="applications",
    )

    class Meta:
        managed = False
        db_table = "applications"
        ordering = ["-applied_on", "-id"]

    def __str__(self):
        return f"{self.company} - {self.role}"


class EmailEvent(models.Model):
    message_id = models.CharField(max_length=500, unique=True)
    sender = models.CharField(max_length=300, blank=True, null=True)
    subject = models.CharField(max_length=500, blank=True, null=True)
    received_at = models.DateTimeField(blank=True, null=True)
    detected_status = models.CharField(max_length=10, choices=Status.choices, blank=True, null=True)
    application = models.ForeignKey(
        Application, on_delete=models.CASCADE, null=True,
        db_column="application_id", related_name="email_events",
    )

    class Meta:
        managed = False
        db_table = "email_events"
        ordering = ["-received_at"]

    def __str__(self):
        return self.subject or self.message_id
