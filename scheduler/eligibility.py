from .models import normalize_gender

class EligibilityChecker:
    def __init__(self, dataset):
        self.curriculum = dataset["curriculum"]
        self.prerequisites = dataset["prerequisites"]

    def prerequisite_failures(self, course_code, passed_codes):
        relation = self.prerequisites.get(str(course_code), {})
        failures = []
        for rule in relation.get("prerequisites", []):
            required_code = str(rule["course_code"])
            condition = rule.get("condition", "passed")
            if condition == "passed" and required_code not in passed_codes:
                failures.append(required_code)
        # Corequisites are intentionally not treated as prerequisites:
        # their semantics need explicit source data before implementation.
        return failures

    def offering_allowed(self, offering, student_gender):
        restriction = normalize_gender(offering.get("gender_restriction"))
        if restriction is not None and restriction != student_gender:
            return False, "محدودیت جنسیتی"
        if offering.get("status") not in (None, "open"):
            return False, "ارائه بسته است"
        if offering.get("schedule_status") != "parsed":
            return False, "زمان‌بندی قابل استفاده نیست"
        sessions = offering.get("sessions") or []
        if not sessions:
            return False, "زمان کلاس ثبت نشده است"
        return True, None
