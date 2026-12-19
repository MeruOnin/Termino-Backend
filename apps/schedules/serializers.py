from rest_framework import serializers

class ScheduleGenerateSerializer(serializers.Serializer):
    first_name = serializers.CharField(max_length=100, trim_whitespace=True)
    last_name = serializers.CharField(max_length=100, trim_whitespace=True)
    gender = serializers.ChoiceField(choices=["male", "female"])
    current_term = serializers.IntegerField(min_value=1, max_value=20)
    is_last_term = serializers.BooleanField(default=False)
    diploma_type = serializers.ChoiceField(choices=["technical_software", "other"])
    days_per_week = serializers.IntegerField(min_value=1, max_value=6)
    max_units = serializers.IntegerField(min_value=1, max_value=30)
    earliest_time = serializers.RegexField(r"^(?:[01]\d|2[0-3]):[0-5]\d$", default="08:00")
    latest_time = serializers.RegexField(r"^(?:[01]\d|2[0-3]):[0-5]\d$", default="17:00")
    max_gap_minutes = serializers.IntegerField(min_value=0, max_value=360, default=30)
    max_general_courses = serializers.IntegerField(min_value=0, max_value=10, default=2)
    passed_courses = serializers.ListField(child=serializers.CharField(max_length=30), required=False, default=list, max_length=200)
    remaining_courses = serializers.ListField(child=serializers.CharField(max_length=30), required=False, default=list, max_length=200)
    failed_courses = serializers.ListField(child=serializers.CharField(max_length=30), required=False, default=list, max_length=100)
    required_courses = serializers.ListField(child=serializers.CharField(max_length=30), required=False, default=list, max_length=100)
    difficulty_overrides = serializers.DictField(child=serializers.ChoiceField(choices=["heavy", "medium", "light"]), required=False, default=dict)

    def validate(self, attrs):
        if attrs["earliest_time"] > attrs["latest_time"]:
            raise serializers.ValidationError({"latest_time": "ساعت پایان باید بعد از ساعت شروع باشد."})
        if set(attrs["passed_courses"]) & set(attrs["failed_courses"]):
            raise serializers.ValidationError({"failed_courses": "یک درس نمی‌تواند هم‌زمان در فهرست پاس‌شده و افتاده باشد."})
        return attrs
