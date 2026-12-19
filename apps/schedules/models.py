import uuid
from django.db import models

class ScheduleRequest(models.Model):
    """One row per schedule-generation attempt; stores a snapshot of inputs and top plan."""
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    first_name = models.CharField(max_length=100)
    last_name = models.CharField(max_length=100)
    gender = models.CharField(max_length=10)
    current_term = models.PositiveSmallIntegerField()
    is_last_term = models.BooleanField(default=False)
    diploma_type = models.CharField(max_length=32)
    days_per_week = models.PositiveSmallIntegerField()
    max_units = models.PositiveSmallIntegerField()
    earliest_time = models.CharField(max_length=5)
    latest_time = models.CharField(max_length=5)
    max_general_courses = models.PositiveSmallIntegerField(default=2)
    max_gap_minutes = models.PositiveSmallIntegerField(default=30)
    passed_courses = models.JSONField(default=list)
    failed_courses = models.JSONField(default=list)
    required_courses = models.JSONField(default=list)
    difficulty_overrides = models.JSONField(default=dict)
    # Full normalized request for audit/analytics; don't put secrets here.
    request_payload = models.JSONField(default=dict)
    # The highest-scoring plan only, as requested. Null when no valid plan exists.
    best_plan = models.JSONField(null=True, blank=True)
    plans_count = models.PositiveSmallIntegerField(default=0)
    best_plan_score = models.FloatField(null=True, blank=True)
    returned_warnings = models.JSONField(default=list)
    semester = models.CharField(max_length=40, blank=True, default="")
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["created_at", "current_term"]),
            models.Index(fields=["diploma_type", "gender"]),
        ]
        verbose_name = "درخواست برنامه‌ریزی"
        verbose_name_plural = "درخواست‌های برنامه‌ریزی"

    def __str__(self):
        return f"{self.first_name} {self.last_name} - {self.created_at:%Y-%m-%d %H:%M}"
