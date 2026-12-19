from django.contrib import admin
from .models import ScheduleRequest

@admin.register(ScheduleRequest)
class ScheduleRequestAdmin(admin.ModelAdmin):
    list_display = ("first_name", "last_name", "current_term", "is_last_term", "diploma_type", "plans_count", "best_plan_score", "created_at")
    list_filter = ("current_term", "is_last_term", "diploma_type", "gender", "created_at")
    search_fields = ("first_name", "last_name", "id")
    readonly_fields = ("id", "created_at", "request_payload", "best_plan", "returned_warnings")
    date_hierarchy = "created_at"
    ordering = ("-created_at",)
