from dataclasses import dataclass, field
from typing import Any

DAY_NAMES = {
    0: "شنبه", 1: "یکشنبه", 2: "دوشنبه", 3: "سه‌شنبه",
    4: "چهارشنبه", 5: "پنجشنبه", 6: "جمعه"
}
DAY_ALIASES = {
    "saturday": 0, "sunday": 1, "monday": 2, "tuesday": 3,
    "wednesday": 4, "thursday": 5, "friday": 6,
    "شنبه": 0, "یکشنبه": 1, "يکشنبه": 1, "دوشنبه": 2,
    "سه شنبه": 3, "سه‌شنبه": 3, "چهارشنبه": 4,
    "پنجشنبه": 5, "پنج شنبه": 5, "پنج‌شنبه": 5, "جمعه": 6,
}

def normalize_gender(value: str | None) -> str | None:
    if value is None:
        return None
    v = str(value).strip().lower()
    if v in {"زن", "خانم", "female", "f"}:
        return "female"
    if v in {"مرد", "آقا", "male", "m"}:
        return "male"
    return None

def to_minutes(value: str | int | None) -> int | None:
    if value is None:
        return None
    if isinstance(value, int):
        return value
    parts = str(value).strip().split(":")
    if len(parts) != 2:
        raise ValueError(f"زمان نامعتبر است: {value!r}؛ قالب صحیح HH:MM است")
    hour, minute = map(int, parts)
    if not (0 <= hour <= 23 and 0 <= minute <= 59):
        raise ValueError(f"زمان خارج از محدوده است: {value!r}")
    return hour * 60 + minute

def format_time(minutes: int) -> str:
    return f"{minutes // 60:02d}:{minutes % 60:02d}"

@dataclass
class StudentRequest:
    first_name: str
    last_name: str
    gender: str
    current_term: int
    is_last_term: bool
    days_per_week: int
    max_units: int
    earliest_time: str = "07:00"
    latest_time: str = "18:00"
    max_gap_minutes: int = 30
    passed_courses: list[str] = field(default_factory=list)
    failed_courses: list[str] = field(default_factory=list)
    required_courses: list[str] = field(default_factory=list)
    diploma_type: str = "other"  # technical_software | other
    # Optional manual difficulty tags: {"course_code": "heavy|medium|light"}
    difficulty_overrides: dict[str, str] = field(default_factory=dict)
    max_general_courses: int = 2

    def __post_init__(self):
        self.gender = normalize_gender(self.gender) or str(self.gender)
        self.diploma_type = str(self.diploma_type).strip().lower()
        if self.diploma_type not in {"technical_software", "other"}:
            raise ValueError("diploma_type باید technical_software یا other باشد")
        if not 0 <= self.max_general_courses <= 10:
            raise ValueError("max_general_courses باید بین ۰ تا ۱۰ باشد")
        self.passed_courses = [str(x) for x in self.passed_courses]
        self.failed_courses = [str(x) for x in self.failed_courses]
        self.required_courses = [str(x) for x in self.required_courses]
        if not 1 <= self.days_per_week <= 6:
            raise ValueError("days_per_week باید بین ۱ تا ۶ باشد")
        if self.max_gap_minutes < 0:
            raise ValueError("max_gap_minutes نمی‌تواند منفی باشد")
        if self.max_units <= 0:
            raise ValueError("max_units باید بزرگ‌تر از صفر باشد")
        if self.current_term < 1:
            raise ValueError("current_term باید حداقل ۱ باشد")
        if self.gender not in {"female", "male"}:
            raise ValueError("gender باید زن/female یا مرد/male باشد")
        if to_minutes(self.earliest_time) > to_minutes(self.latest_time):
            raise ValueError("ساعت شروع مجاز نباید بعد از ساعت پایان مجاز باشد")

    @classmethod
    def from_dict(cls, data: dict[str, Any]):
        return cls(**data)
