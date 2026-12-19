from django.db import transaction
from rest_framework import status
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.permissions import AllowAny
from .models import ScheduleRequest
from .serializers import ScheduleGenerateSerializer
from .services import generate_schedule

class HealthView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]
    throttle_classes = []

    def get(self, request):
        return Response({"status": "ok", "service": "unitplan-api", "api_version": "v1"})

class ScheduleGenerateView(APIView):
    authentication_classes = []
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = ScheduleGenerateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        payload = serializer.validated_data

        try:
            result = generate_schedule(payload)
        except (ValueError, KeyError, TypeError) as exc:
            return Response({
                "success": False,
                "error": {"code": "INVALID_SCHEDULE_INPUT", "message": str(exc)},
            }, status=status.HTTP_400_BAD_REQUEST)
        except FileNotFoundError:
            # This is a server deployment/data error, not a client input error.
            return Response({
                "success": False,
                "error": {"code": "SCHEDULER_DATA_UNAVAILABLE", "message": "داده‌های موتور زمان‌بندی در دسترس نیستند."},
            }, status=status.HTTP_503_SERVICE_UNAVAILABLE)

        plans = result.get("plans", [])
        best_plan = max(plans, key=lambda p: p.get("score", float("-inf"))) if plans else None
        student = result.get("student", {})
        requested = result.get("requested", {})

        with transaction.atomic():
            record = ScheduleRequest.objects.create(
                first_name=payload["first_name"],
                last_name=payload["last_name"],
                gender=payload["gender"],
                current_term=payload["current_term"],
                is_last_term=payload["is_last_term"],
                diploma_type=payload["diploma_type"],
                days_per_week=payload["days_per_week"],
                max_units=payload["max_units"],
                earliest_time=payload["earliest_time"],
                latest_time=payload["latest_time"],
                max_general_courses=payload["max_general_courses"],
                max_gap_minutes=payload["max_gap_minutes"],
                passed_courses=payload["passed_courses"],
                failed_courses=payload["failed_courses"],
                required_courses=payload["required_courses"],
                difficulty_overrides=payload["difficulty_overrides"],
                request_payload=payload,
                best_plan=best_plan,
                plans_count=len(plans),
                best_plan_score=best_plan.get("score") if best_plan else None,
                returned_warnings=result.get("warnings", []),
                semester=str(result.get("semester") or ""),
            )

        # Stable, UI-oriented envelope: all plans share the same structure.
        response_data = {
            "success": True,
            "request_id": str(record.id),
            "generated_at": record.created_at.isoformat(),
            "student": student,
            "semester": result.get("semester"),
            "data_freshness": result.get("data_freshness"),
            "request": {
                "days_per_week": requested.get("days_per_week"),
                "max_units": requested.get("max_units"),
                "earliest_time": requested.get("earliest_time"),
                "latest_time": requested.get("latest_time"),
                "max_general_courses": requested.get("max_general_courses"),
            },
            "summary": {
                "plans_count": len(plans),
                "best_plan_rank": best_plan.get("rank") if best_plan else None,
                "best_plan_score": best_plan.get("score") if best_plan else None,
                "has_valid_schedule": bool(plans),
            },
            "plans": plans,
            "warnings": result.get("warnings", []),
            "meta": result.get("meta", {}),
        }
        return Response(response_data, status=status.HTTP_200_OK)
