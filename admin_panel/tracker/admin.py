"""Admin screens: search, filters, inline emails, and bulk status changes."""
from pathlib import Path

from django.contrib import admin
from django.db.models import Count
from django.utils.html import format_html

from .models import Application, EmailEvent, Resume, Status


class EmailEventInline(admin.TabularInline):
    model = EmailEvent
    extra = 0
    can_delete = False
    fields = ("received_at", "sender", "subject", "detected_status")
    readonly_fields = fields

    def has_add_permission(self, request, obj=None):
        return False  # emails come from /mail/sync, not from the admin


def _status_action(status):
    def action(modeladmin, request, queryset):
        updated = queryset.update(status=status)
        modeladmin.message_user(request, f"{updated} application(s) marked as {status.label}.")
    action.__name__ = f"mark_{status.value.lower()}"
    action.short_description = f"Mark selected as {status.label}"
    return action


@admin.register(Application)
class ApplicationAdmin(admin.ModelAdmin):
    list_display = ("company", "role", "status_badge", "applied_on", "location", "resume", "email_count")
    list_filter = ("status", "applied_on", "resume")
    search_fields = ("company", "role", "notes")
    date_hierarchy = "applied_on"
    list_per_page = 50
    actions = [_status_action(s) for s in (Status.INTERVIEW, Status.OFFER, Status.REJECTED, Status.WITHDRAWN)]
    readonly_fields = ("updated_at",)
    inlines = [EmailEventInline]
    fieldsets = (
        (None, {"fields": ("company", "role", "status", "applied_on", "resume")}),
        ("Details", {"fields": ("location", "job_url", "notes", "updated_at")}),
    )

    _COLORS = {
        "APPLIED": "#6b7280", "ASSESSMENT": "#2563eb", "INTERVIEW": "#7c3aed",
        "OFFER": "#16a34a", "REJECTED": "#dc2626", "WITHDRAWN": "#9ca3af",
    }

    def get_queryset(self, request):
        # Count emails in the same query (avoids one extra query per row: N+1).
        return super().get_queryset(request).select_related("resume").annotate(_emails=Count("email_events"))

    @admin.display(description="Status", ordering="status")
    def status_badge(self, obj):
        return format_html(
            '<span style="background:{};color:#fff;padding:2px 8px;border-radius:10px">{}</span>',
            self._COLORS.get(obj.status, "#6b7280"), obj.get_status_display(),
        )

    @admin.display(description="Emails", ordering="_emails")
    def email_count(self, obj):
        return obj._emails


@admin.register(Resume)
class ResumeAdmin(admin.ModelAdmin):
    list_display = ("label", "original_filename", "size_kb", "uploaded_at", "times_used", "download")
    search_fields = ("label", "original_filename")
    readonly_fields = ("original_filename", "stored_path", "content_type", "size_bytes", "uploaded_at")

    def has_add_permission(self, request):
        return False  # upload through POST /resumes so files are validated and stored safely

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(_used=Count("applications"))

    @admin.display(description="Size")
    def size_kb(self, obj):
        return f"{obj.size_bytes / 1024:.0f} KB"

    @admin.display(description="Used in", ordering="_used")
    def times_used(self, obj):
        return obj._used

    @admin.display(description="File")
    def download(self, obj):
        return format_html('<a href="/resumes/{}/download">Download</a>', obj.pk)

    # Deleting in the admin must also delete the file on disk, like DELETE /resumes/{id}.
    def delete_model(self, request, obj):
        path = Path(obj.stored_path)
        super().delete_model(request, obj)
        path.unlink(missing_ok=True)

    def delete_queryset(self, request, queryset):
        paths = [Path(r.stored_path) for r in queryset]
        super().delete_queryset(request, queryset)
        for path in paths:
            path.unlink(missing_ok=True)


@admin.register(EmailEvent)
class EmailEventAdmin(admin.ModelAdmin):
    list_display = ("received_at", "sender", "subject", "detected_status", "application")
    list_filter = ("detected_status",)
    search_fields = ("sender", "subject", "application__company")
    readonly_fields = ("message_id", "sender", "subject", "received_at", "detected_status", "application")

    def has_add_permission(self, request):
        return False
