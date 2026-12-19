import uuid
from django.db import migrations, models

class Migration(migrations.Migration):
    initial = True
    dependencies = []
    operations = [
        migrations.CreateModel(
            name="ScheduleRequest",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("first_name", models.CharField(max_length=100)),
                ("last_name", models.CharField(max_length=100)),
                ("gender", models.CharField(max_length=10)),
                ("current_term", models.PositiveSmallIntegerField()),
                ("is_last_term", models.BooleanField(default=False)),
                ("diploma_type", models.CharField(max_length=32)),
                ("days_per_week", models.PositiveSmallIntegerField()),
                ("max_units", models.PositiveSmallIntegerField()),
                ("earliest_time", models.CharField(max_length=5)),
                ("latest_time", models.CharField(max_length=5)),
                ("max_general_courses", models.PositiveSmallIntegerField(default=2)),
                ("max_gap_minutes", models.PositiveSmallIntegerField(default=30)),
                ("passed_courses", models.JSONField(default=list)),
                ("failed_courses", models.JSONField(default=list)),
                ("required_courses", models.JSONField(default=list)),
                ("difficulty_overrides", models.JSONField(default=dict)),
                ("request_payload", models.JSONField(default=dict)),
                ("best_plan", models.JSONField(blank=True, null=True)),
                ("plans_count", models.PositiveSmallIntegerField(default=0)),
                ("best_plan_score", models.FloatField(blank=True, null=True)),
                ("returned_warnings", models.JSONField(default=list)),
                ("semester", models.CharField(blank=True, default="", max_length=40)),
                ("created_at", models.DateTimeField(auto_now_add=True, db_index=True)),
            ],
            options={
                "verbose_name": "درخواست برنامه‌ریزی",
                "verbose_name_plural": "درخواست‌های برنامه‌ریزی",
                "ordering": ["-created_at"],
            },
        ),
        migrations.AddIndex(
            model_name="schedulerequest",
            index=models.Index(fields=["created_at", "current_term"], name="schedules_created_term_idx"),
        ),
        migrations.AddIndex(
            model_name="schedulerequest",
            index=models.Index(fields=["diploma_type", "gender"], name="schedules_diploma_gender_idx"),
        ),
    ]
