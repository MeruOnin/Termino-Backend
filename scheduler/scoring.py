from .models import format_time

def estimated_difficulty(course, override=None):
    """Approximation only: the source files do not contain a difficulty field."""
    if override in {"heavy", "medium", "light"}:
        return {"heavy": 3, "medium": 2, "light": 1}[override]
    units = int(course.get("total_units", 0) or 0)
    theory = int(course.get("theory_units", 0) or 0)
    if units >= 3 or (units >= 2 and theory >= 2):
        return 3
    if units == 2:
        return 2
    return 1

def schedule_metrics(selected, day_names):
    by_day = {d: [] for d in day_names}
    for item in selected:
        for s in item["sessions"]:
            by_day[s["day"]].append((s["start"], s["end"], item))
    gaps, daily_load = [], {}
    heavy_days = 0
    for day, entries in by_day.items():
        entries.sort(key=lambda x: x[0])
        daily_load[day] = len(entries)
        difficulties = []
        for i, (start, end, item) in enumerate(entries):
            difficulties.append(item["difficulty"])
            if i:
                gap = start - entries[i-1][1]
                if gap >= 0:
                    gaps.append(gap)
        if sum(difficulties) >= 6 or difficulties.count(3) >= 2:
            heavy_days += 1
    return {
        "gaps": gaps,
        "daily_load": daily_load,
        "heavy_days": heavy_days,
        "max_gap_minutes": max(gaps, default=0),
        "total_gap_minutes": sum(gaps),
    }

def score_schedule(selected, request, day_set, min_units):
    units = sum(x["units"] for x in selected)
    metrics = schedule_metrics(selected, day_set)
    # Main objectives: reach unit target, honor backlog, avoid heavy days,
    # and keep inter-class gaps reasonably short (prefer 5-30 minutes).
    score = units * 20
    if units >= min_units:
        score += 100
    else:
        score -= (min_units - units) * 35
    score += sum(x["priority"] for x in selected)
    score -= metrics["heavy_days"] * 35
    for gap in metrics["gaps"]:
        if gap == 0:
            score -= 4
        elif 5 <= gap <= 30:
            score += 8
        elif gap < 5:
            score -= 2
        else:
            # Long breaks remain legal, but become increasingly unattractive.
            score -= 5 + (gap - 30) * 0.8
    score -= metrics["max_gap_minutes"] * 0.35
    loads = list(metrics["daily_load"].values())
    if loads:
        score -= (max(loads) - min(loads)) * 3
    return score, metrics
