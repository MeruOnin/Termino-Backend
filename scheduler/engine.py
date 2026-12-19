from pathlib import Path
from .loader import DataLoader
from .eligibility import EligibilityChecker
from .optimizer import ScheduleOptimizer
from .models import DAY_NAMES
from .scoring import estimated_difficulty

REQUIRED_BRIDGING_COURSES = {"55113", "55100", "55033"}
UNSCHEDULED_COORDINATION_COURSES = {"5990114704", "5990156372"}  # پروژه، کارآموزی

class ScheduleEngine:
    def __init__(self, data_dir="data"):
        self.dataset = DataLoader(data_dir).load()
        self.checker = EligibilityChecker(self.dataset)
        self.optimizer = ScheduleOptimizer(self.dataset)

    def _candidate_courses(self, request, effective_last_term=None):
        passed = set(request.passed_courses)
        failed = set(request.failed_courses)
        required = set(request.required_courses)
        bridging_courses = (
            REQUIRED_BRIDGING_COURSES - passed
            if request.diploma_type != "technical_software" else set()
        )
        if effective_last_term is None:
            effective_last_term = request.is_last_term
        candidates, warnings = [], []
        # Count passed credits from the merged semester course data so codes
        # absent from the curriculum chart are not silently ignored.
        passed_units = sum(
            int(self.dataset["courses"].get(code, {}).get("total_units", 0) or 0)
            for code in passed
        )
        coordination_eligible = request.current_term >= 4 and passed_units >= 50
        all_codes = set(self.dataset["courses"])
        missing_required = required - all_codes
        if missing_required:
            warnings.append({
                "code": "required_course_not_offered",
                "courses": sorted(missing_required),
                "message": "درس اجباری در فایل ارائه‌های این ترم پیدا نشد."
            })

        for code, raw in self.dataset["courses"].items():
            if request.diploma_type == "technical_software" and code in REQUIRED_BRIDGING_COURSES:
                continue
            if code in passed:
                continue
            is_coordination = code in UNSCHEDULED_COORDINATION_COURSES
            if is_coordination and not coordination_eligible:
                continue
            curriculum = self.dataset["curriculum"].get(code)
            term = curriculum.get("term") if curriculum else None
            if not effective_last_term and term is not None and term > request.current_term and code not in required:
                continue
            prereq_failures = self.checker.prerequisite_failures(code, passed)
            if prereq_failures:
                if code in required:
                    warnings.append({
                        "code": "required_prerequisite_missing",
                        "course": code,
                        "missing_prerequisites": prereq_failures,
                    })
                continue
            # Only offerings with known sessions are selectable, except project/internship.
            units = int(raw.get("total_units", 0) or 0)
            if units <= 0:
                continue
            course_type = curriculum.get("course_type") if curriculum else (
                "general" if "general" in raw.get("sources", []) else "unknown"
            )
            if code in required:
                priority = 10000
            elif code in bridging_courses:
                # Bridging courses are strongly preferred, but are not hard
                # requirements: an unavailable section must not block a plan.
                priority = 900
            elif code in failed:
                priority = 500
            elif effective_last_term:
                priority = 100 + (5 - (term or request.current_term))
            elif term is not None and term < request.current_term:
                priority = 200 + (request.current_term - term) * 10
            elif term == request.current_term:
                priority = 150
            else:
                priority = 50
            difficulty = estimated_difficulty(raw, request.difficulty_overrides.get(code))
            candidates.append({
                "course_code": code,
                "course_name": raw["course_name"],
                "units": units,
                "theory_units": raw.get("theory_units", 0),
                "practical_units": raw.get("practical_units", 0),
                "offerings": raw.get("offerings", []),
                "course_type": course_type,
                "recommended_term": term,
                "difficulty": difficulty,
                "priority": priority,
                "is_general": "general" in raw.get("sources", []) or course_type in {"general", "general-skill"},
                "is_coordination": is_coordination,
            })

        # Report bridging courses that cannot be taken within the student's
        # current eligibility and time window. They remain optional candidates.
        candidate_by_code = {c["course_code"]: c for c in candidates}
        for code in sorted(bridging_courses):
            course = candidate_by_code.get(code)
            options = (
                self.optimizer._prepare_options(
                    course, request, set(range(6)), self.checker, passed
                ) if course else []
            )
            if not options:
                warnings.append({
                    "code": "bridging_course_unavailable",
                    "course": code,
                    "message": "درس جبرانی پاس‌نشده در بازه زمانی یا شرایط ارائه فعلی قابل اخذ نیست؛ در اولویت ترم‌های بعد باقی می‌ماند."
                })

        for code in sorted(required):
            if code in passed:
                warnings.append({
                    "code": "required_already_passed",
                    "course": code,
                    "message": "درس اجباری در فهرست دروس پاس‌شده نیز وجود دارد."
                })
        if not coordination_eligible:
            warnings.append({
                "code": "coordination_courses_not_eligible",
                "passed_units": passed_units,
                "required_passed_units": 50,
                "required_term": 4,
                "message": "برای اخذ پروژه و کارآموزی، دانشجو باید حداقل ترم چهارم و دارای حداقل ۵۰ واحد پاس‌شده باشد."
            })
        return candidates, warnings

    def build(self, request):
        if isinstance(request, dict):
            from .models import StudentRequest
            request = StudentRequest.from_dict(request)
        passed = set(request.passed_courses)
        # Only user-declared required courses are hard requirements.
        # Bridging courses are handled as high-priority optional candidates.
        required = set(request.required_courses) - passed
        # Estimate remaining mandatory curriculum credits. Optional-selective
        # courses are excluded because they are alternatives, not all required.
        remaining_units = sum(
            int(course.get("total_units", 0) or 0)
            for code, course in self.dataset["curriculum"].items()
            if code not in passed and course.get("course_type") != "optional-selective"
        )
        effective_last_term = bool(request.is_last_term or remaining_units < 26)
        candidates, warnings = self._candidate_courses(request, effective_last_term)
        # Estimate the maximum exact unit total that can be assembled from
        # offerings matching gender and time limits, before checking clashes.
        available = []
        for course in candidates:
            options = self.optimizer._prepare_options(
                course, request, set(range(6)), self.checker, passed
            )
            if options:
                available.append(course)
        reachable_units = {(0, 0)}
        for course in available:
            next_values = set()
            general_add = int(course.get("is_general", False))
            for total, general_count in reachable_units:
                value = total + course["units"]
                generals = general_count + general_add
                if value <= request.max_units and generals <= request.max_general_courses:
                    next_values.add((value, generals))
            reachable_units |= next_values
        max_reachable_units = max((u for u, _ in reachable_units), default=0)
        plans = self.optimizer.generate(candidates, request, self.checker, passed, required)

        output_plans = []
        for rank, plan in enumerate(plans, 1):
            days = {}
            for day in plan["day_set"]:
                days[day] = []
            for item in plan["selected"]:
                for session in item["sessions"]:
                    days.setdefault(session["day"], []).append({
                        "course_code": item["course_code"],
                        "course_name": item["course_name"],
                        "offering_code": item["offering"]["offering_code"],
                        "instructor": item["offering"]["instructor"],
                        "start": session["start"],
                        "end": session["end"],
                        "start_time": f'{session["start"]//60:02d}:{session["start"]%60:02d}',
                        "end_time": f'{session["end"]//60:02d}:{session["end"]%60:02d}',
                        "location": item["offering"]["location"],
                        "units": item["units"],
                        "difficulty": item["difficulty"],
                    })
            for day in days:
                days[day].sort(key=lambda x: x["start"])
            coordination = [
                {"course_code": x["course_code"], "course_name": x["course_name"],
                 "units": x["units"], "offering_code": x["offering"]["offering_code"],
                 "instructor": x["offering"].get("instructor"),
                 "note": "فاقد زمان‌بندی کلاس؛ برای هماهنگی با مدیر گروه و استاد"}
                for x in plan["selected"] if x.get("is_coordination")
            ]
            units = sum(x["units"] for x in plan["selected"])
            output_plans.append({
                "rank": rank,
                "score": round(plan["score"], 2),
                "total_units": units,
                "requested_units": request.max_units,
                "shortfall_units": max(0, request.max_units - units),
                "is_exact_unit_target": units == request.max_units,
                "day_count": len(plan["day_set"]),
                "max_gap_minutes_in_plan": plan.get("max_gap_minutes_in_plan", 0),
                "days": [
                    {"day": day, "day_name": DAY_NAMES[day], "classes": days[day]}
                    for day in sorted(days)
                ],
                "coordination_courses": coordination,
                "selected_courses": [
                    {
                        "course_code": x["course_code"],
                        "course_name": x["course_name"],
                        "units": x["units"],
                        "offering_code": x["offering"]["offering_code"],
                        "instructor": x["offering"]["instructor"],
                        "course_type": x.get("course_type"),
                        "is_general": x.get("is_general", False),
                        "is_coordination": x.get("is_coordination", False),
                    } for x in plan["selected"]
                ],
                "metrics": plan["metrics"],
            })

        if plans and any(p["total_units"] != request.max_units for p in output_plans):
            best_units = max(p["total_units"] for p in output_plans)
            warnings.append({
                "code": "best_effort_unit_target",
                "requested_units": request.max_units,
                "suggested_units": best_units,
                "shortfall_units": request.max_units - best_units,
                "message": f"برنامه جایگزین با {best_units} واحد ارائه شده است؛ با ارائه‌ها و محدودیت‌های فعلی، تکمیل {request.max_units} واحد در برنامه معتبر پیدا نشد. این پیشنهاد کمبود واحد را پنهان نمی‌کند."
            })
        elif not plans:
            warnings.append({
                "code": "no_valid_course_combination",
                "message": "با اطلاعات فعلی حتی یک ترکیب معتبر از دروس قابل ارائه ساخته نشد؛ لازم است داده‌های ارائه، پیش‌نیازها یا دروس اجباری بررسی شوند. موتور از ساخت برنامه دارای تداخل یا شرایط ثبت‌نام نامعتبر خودداری کرده است."
            })
        if plans and any(p.get("max_gap_minutes_in_plan", 0) > request.max_gap_minutes for p in output_plans):
            used = max(p.get("max_gap_minutes_in_plan", 0) for p in output_plans)
            warnings.append({
                "code": "long_breaks_in_schedule",
                "preferred_max_gap_minutes": request.max_gap_minutes,
                "actual_max_gap_minutes": used,
                "message": f"فاصله {request.max_gap_minutes} دقیقه‌ای به‌عنوان ترجیح در نظر گرفته شد، نه شرط حذف کلاس؛ در یکی از برنامه‌ها فاصله بین دو کلاس تا {used} دقیقه است."
            })

        return {
            "student": {
                "first_name": request.first_name,
                "last_name": request.last_name,
                "diploma_type": request.diploma_type,
                "current_term": request.current_term,
                "is_last_term": effective_last_term,
                "remaining_mandatory_units_estimate": remaining_units,
                "passed_units": sum(
                    int(self.dataset["courses"].get(code, {}).get("total_units", 0) or 0)
                    for code in passed
                ),
                "coordination_courses_eligible": request.current_term >= 4 and sum(
                    int(self.dataset["courses"].get(code, {}).get("total_units", 0) or 0)
                    for code in passed
                ) >= 50,
            },
            "semester": self.dataset["semester"],
            "data_freshness": self.dataset["data_freshness"],
            "requested": {
                "days_per_week": request.days_per_week,
                "max_units": request.max_units,
                "minimum_target_units": request.max_units,
                "earliest_time": request.earliest_time,
                "latest_time": request.latest_time,
                "max_general_courses": request.max_general_courses,
            },
            "plans": output_plans,
            "warnings": warnings,
            "meta": {
                "candidate_courses": len(candidates),
                "courses_with_usable_offerings_in_time_window": len(available),
                "maximum_possible_units_before_timetable_conflicts": max_reachable_units,
                "last_term_rule": "ترم آخر در صورت اعلام دانشجو یا کمتر بودن واحدهای الزامی باقی‌مانده از ۲۶ واحد فعال می‌شود.",
                "returned_plans": len(output_plans),
                "general_course_limit": request.max_general_courses,
                "requested_max_gap_minutes": request.max_gap_minutes,
                "gap_policy": "حداکثر فاصله درخواستی یک ترجیح نرم است؛ تداخل زمانی واقعی ممنوع است اما فاصله طولانی با جریمه امتیازی مدیریت می‌شود.",
                "bridging_course_rule": "سه درس جبرانی پاس‌نشده برای دیپلم‌های غیر از فنی‌وحرفه‌ای نرم‌افزار اولویت بسیار بالا دارند؛ اگر ارائه قابل اخذ در محدودیت‌های دانشجو نداشته باشند، مانع ساخت برنامه نمی‌شوند.",
                "unscheduled_course_rule": "پروژه و کارآموزی فقط از ترم چهارم و پس از پاس کردن حداقل ۵۰ واحد قابل انتخاب‌اند.",
                "unit_target_rule": "ابتدا هدف دقیق جست‌وجو می‌شود؛ اگر با داده‌های فعلی شدنی نباشد، بالاترین مجموع واحد معتبر به‌عنوان پیشنهاد جایگزین همراه با کمبود واحد گزارش می‌شود.",
                "note": "این خروجی پیشنهاد برنامه است و ثبت‌نام قطعی یا تضمین ظرفیت کلاس محسوب نمی‌شود."
            }
        }
