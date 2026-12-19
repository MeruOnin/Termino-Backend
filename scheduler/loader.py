import json
from pathlib import Path

class DataLoader:
    def __init__(self, data_dir: str | Path):
        self.data_dir = Path(data_dir)

    def _read(self, filename):
        path = self.data_dir / filename
        if not path.exists():
            raise FileNotFoundError(f"فایل داده پیدا نشد: {path}")
        with path.open(encoding="utf-8") as f:
            return json.load(f)

    def load(self):
        curriculum_general = self._read("curriculum-general.json")
        curriculum = self._read("curriculum.json")
        prerequisites = self._read("prerequisites.json")
        general = self._read("semester-general-4051.json")
        specialized = self._read("semester-specialized.json")

        curriculum_general_by_code = {str(c["course_code"]): c for c in curriculum_general["courses"]}
        curriculum_by_code = {str(c["course_code"]): c for c in curriculum["courses"]}
        prereq_by_code = {str(r["course_code"]): r for r in prerequisites.get("relations", [])}

        # Merge same course code if it appears in both offering files.
        courses = {}
        for source_name, source in (("general", general), ("specialized", specialized)):
            for raw in source.get("courses", []):
                code = str(raw["course_code"])
                if code not in courses:
                    courses[code] = {
                        "course_code": code,
                        "course_name": raw.get("course_name", code),
                        "theory_units": raw.get("theory_units", 0) or 0,
                        "practical_units": raw.get("practical_units", 0) or 0,
                        "total_units": raw.get("total_units", 0) or 0,
                        "offerings": [],
                        "sources": [],
                    }
                courses[code]["offerings"].extend(raw.get("offerings", []))
                courses[code]["sources"].append(source_name)

        return {
            "curriculum_general": curriculum_general_by_code,
            "curriculum": curriculum_by_code,
            "prerequisites": prereq_by_code,
            "courses": courses,
            "semester": general.get("semester", specialized.get("semester")),
            "week": general.get("week", specialized.get("week", {})),
            "data_freshness": {
                "general": general.get("data_freshness"),
                "specialized": specialized.get("data_freshness"),
            },
            
        }
