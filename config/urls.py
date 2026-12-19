from django.urls import path, include
from django.contrib import admin
from apps.schedules.views import HealthView

urlpatterns = [
    path('admin/', admin.site.urls),
    path("api/v1/health/", HealthView.as_view(), name="health"),
    path("api/v1/", include("apps.schedules.urls")),
]