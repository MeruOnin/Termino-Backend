from itertools import combinations
from .models import DAY_NAMES, to_minutes, normalize_gender
from .scoring import estimated_difficulty, score_schedule

class ScheduleOptimizer:
    def __init__(self, dataset, max_nodes_per_dayset=6000, max_options_per_course=30):
        self.dataset = dataset
        self.max_nodes = max_nodes_per_dayset
        self.max_options = max_options_per_course

    @staticmethod
    def _overlaps(a, b):
        return a["day"] == b["day"] and a["start"] < b["end"] and b["start"] < a["end"]

    def _compatible(self, option, selected, max_gap=None):
        """Reject real timetable collisions, never reject a valid class for a long break.

        max_gap is retained for API compatibility only. Break length is a soft
        optimization objective and is penalized by score_schedule instead.
        """
        all_sessions = [dict(x) for item in selected for x in item["sessions"]]
        all_sessions.extend(dict(x) for x in option["sessions"])
        return not any(self._overlaps(a, b) for a, b in combinations(all_sessions, 2))

    def _prepare_options(self, course, request, allowed_days, checker, passed):
        options = []
        for raw in course.get("offerings", []):
            # Project and internship are selectable without a weekly timetable.
            restriction = normalize_gender(raw.get("gender_restriction"))
            if (course.get("is_coordination") and raw.get("status") in (None, "open")
                    and (restriction is None or restriction == request.gender)
                    and not (raw.get("sessions") or [])):
                options.append({
                    "offering_code": str(raw.get("offering_code", "")),
                    "instructor": raw.get("instructor"), "location": raw.get("location"),
                    "sessions": [], "raw_schedule": raw.get("raw_schedule"),
                    "gender_restriction": raw.get("gender_restriction"), "status": raw.get("status"),
                })
                continue
            ok, _ = checker.offering_allowed(raw, request.gender)
            if not ok:
                continue
            sessions = raw.get("sessions") or []
            if any(s.get("day") not in allowed_days for s in sessions):
                continue
            if any(s.get("start") is None or s.get("end") is None or s["start"] >= s["end"]
                   for s in sessions):
                continue
            if any(s["start"] < to_minutes(request.earliest_time)
                   or s["end"] > to_minutes(request.latest_time) for s in sessions):
                continue
            options.append({
                "offering_code": str(raw.get("offering_code", "")),
                "instructor": raw.get("instructor"),
                "location": raw.get("location"),
                "sessions": sessions,
                "raw_schedule": raw.get("raw_schedule"),
                "gender_restriction": raw.get("gender_restriction"),
                "status": raw.get("status"),
            })
        # Keep a manageable number of alternatives, preferring less crowded
        # and earlier ending offerings where the source provides capacity.
        def option_key(o):
            cap = o.get("capacity") or {}
            enrolled, maximum = cap.get("enrolled"), cap.get("maximum")
            occupancy = (enrolled / maximum) if isinstance(enrolled, (int,float)) and maximum else 0
            end_time = max((s["end"] for s in o["sessions"]), default=0)
            start_time = min((s["start"] for s in o["sessions"]), default=0)
            return (occupancy, end_time, start_time, o["offering_code"])
        options.sort(key=option_key)
        # Multiple sections with identical weekly meeting times do not create
        # a new timetable shape. Keep one representative per time pattern.
        distinct = []
        seen_patterns = set()
        for option in options:
            pattern = tuple(sorted((x["day"], x["start"], x["end"]) for x in option["sessions"]))
            if pattern in seen_patterns:
                continue
            seen_patterns.add(pattern)
            distinct.append(option)
        return distinct[:self.max_options]

    def _dayset_search(self, day_set, candidates, request, checker, passed, required_codes,
                       gap_limit=None, target_units=None):
        # gap_limit is retained for compatibility; it is not a hard constraint.
        if target_units is None:
            target_units = request.max_units
        prepared = []
        unavailable_required = []
        for course in candidates:
            code = course["course_code"]
            options = self._prepare_options(course, request, set(day_set), checker, passed)
            if code in required_codes and not options:
                unavailable_required.append(code)
            if options:
                prepared.append((course, options))
        if unavailable_required:
            return None

        # Required and backlog courses are explored first.
        prepared.sort(key=lambda pair: (
            0 if pair[0]["course_code"] in required_codes else 1,
            -pair[0]["priority"], -pair[0]["units"], len(pair[1]), pair[0]["course_code"]
        ))
        # Cheap subset-sum bound: if the exact requested unit total cannot
        # be formed even before timetable conflicts, skip this day-set early.
        reachable = {(0, 0)}
        for course, options in prepared:
            general_add = int(course.get("is_general", False))
            additions = set()
            for total, general_count in reachable:
                new_total = total + course["units"]
                new_general = general_count + general_add
                if new_total <= target_units and new_general <= request.max_general_courses:
                    additions.add((new_total, new_general))
            reachable |= additions
        if not any(total == target_units for total, _ in reachable):
            return None

        best = {"score": float("-inf"), "selected": None, "metrics": None}
        nodes = 0
        suffix_units = [0] * (len(prepared) + 1)
        for i in range(len(prepared)-1, -1, -1):
            suffix_units[i] = suffix_units[i+1] + prepared[i][0]["units"]

        def dfs(index, selected, units, general_count=0):
            nonlocal nodes
            nodes += 1
            if nodes > self.max_nodes:
                return
            if units > target_units or general_count > request.max_general_courses:
                return
            if units + suffix_units[index] < target_units:
                return
            if index == len(prepared):
                chosen_codes = {x["course_code"] for x in selected}
                if not required_codes.issubset(chosen_codes):
                    return
                used_days = {session["day"] for item in selected for session in item["sessions"]}
                if not used_days or not used_days.issubset(set(day_set)):
                    return
                # max_units is the requested exact target, not a ceiling with
                # an automatic two-unit reduction.
                if units != target_units:
                    return
                score, metrics = score_schedule(selected, request, sorted(used_days), target_units)
                if score > best["score"]:
                    best.update(score=score, selected=list(selected), metrics=metrics, actual_days=sorted(used_days))
                return

            course, options = prepared[index]
            code = course["course_code"]
            is_required = code in required_codes
            # Try course offerings first.
            for option in options:
                item = {
                    "course_code": code,
                    "course_name": course["course_name"],
                    "units": course["units"],
                    "sessions": option["sessions"],
                    "offering": option,
                    "difficulty": course["difficulty"],
                    "priority": course["priority"],
                    "course_type": course.get("course_type"),
                    "is_general": course.get("is_general", False),
                    "is_coordination": course.get("is_coordination", False),
                    "recommended_term": course.get("recommended_term"),
                }
                if units + item["units"] <= request.max_units and self._compatible(item, selected, gap_limit):
                    selected.append(item)
                    dfs(index + 1, selected, units + item["units"], general_count + int(item.get("is_general", False)))
                    selected.pop()
            if not is_required:
                dfs(index + 1, selected, units, general_count)

        dfs(0, [], 0, 0)
        if best["selected"] is None:
            return None
        return {**best, "day_set": best.get("actual_days", list(day_set)), "nodes": nodes,
                "target_units": target_units,
                "max_gap_minutes_in_plan": best["metrics"].get("max_gap_minutes", 0)}

    def generate(self, courses, request, checker, passed, required_codes):
        # days_per_week is a maximum. A schedule may use fewer days.
        day_count = request.days_per_week
        daysets = list(combinations(range(6), day_count))  # Friday excluded by default

        # First search for the exact target. If the current offerings cannot
        # produce it, return the highest feasible unit total as a clearly
        # labelled best-effort alternative rather than an empty result.
        for target_units in range(request.max_units, 0, -1):
            results = []
            for day_set in daysets:
                result = self._dayset_search(
                    day_set, courses, request, checker, passed, required_codes,
                    gap_limit=None, target_units=target_units
                )
                if result:
                    results.append(result)
            if not results:
                continue

            results.sort(key=lambda x: x["score"], reverse=True)
            unique, seen = [], set()
            for result in results:
                signature = tuple(sorted(x["offering"]["offering_code"] for x in result["selected"]))
                if signature in seen:
                    continue
                seen.add(signature)
                unique.append(result)
                if len(unique) == 3:
                    break
            return unique
        return []
