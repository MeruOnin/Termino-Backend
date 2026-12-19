from functools import lru_cache
from pathlib import Path
from django.conf import settings
from scheduler import ScheduleEngine, StudentRequest
from scheduler.loader import DataLoader


DATA_DIR = Path(settings.DATA_DIR)

@lru_cache(maxsize=1)
def get_schedule_engine():
    # Engine and its JSON dataset are loaded once per worker process.
    return ScheduleEngine(DATA_DIR)

def generate_schedule(validated_data):
    payload = dict(validated_data)

    if payload.get("is_last_term"):
        dataset = DataLoader(DATA_DIR).load()
        curriculm_general = set(dataset["curriculum_general"].keys())
        all_curriculum_codes = set(dataset["curriculum"].keys())
        all_of_them = curriculm_general | all_curriculum_codes
        remaining_codes = set(str(code) for code in payload.get("remaining_courses"))
        passed_courses = sorted(all_of_them - remaining_codes)
        payload["passed_courses"] = list(passed_courses)
    
    payload.pop("remaining_courses", None)
    
    request = StudentRequest.from_dict(payload)
    return get_schedule_engine().build(request)
