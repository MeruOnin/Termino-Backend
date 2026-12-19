from django.urls import path
from .views import ScheduleGenerateView

urlpatterns = [
    path("schedules/generate/", ScheduleGenerateView.as_view(), name="schedule-generate"),
]
