"""Settings read from the environment (.env), plus fixed lists."""

import os
from dataclasses import dataclass

from dotenv import load_dotenv

COHORTS = ["Allagi", "Telos", "Artemis"]
# What each cohort studies: software engineering or data analytics.
TRACKS = {"Allagi": "SWE", "Telos": "SWE", "Artemis": "DA"}

# The database's CHECK rules in db.py list these too.
POST_TYPES = ("Ask for help", "Share work", "Share a resource", "Social")
TOPICS = ("Coding", "Data", "Mock interviews", "Career", "Projects",
          "Life and interests", "Other")


@dataclass
class Settings:
    db_path: str
    secret_key: str
    fellow_code: str
    alumni_code: str
    staff_code: str


def _required(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise RuntimeError(f"Missing setting {name}. Add it to your .env file.")
    return value


def load_settings() -> Settings:
    load_dotenv()
    settings = Settings(
        db_path=os.environ.get("DB_PATH") or "agora.db",
        secret_key=_required("SECRET_KEY"),
        fellow_code=_required("FELLOW_CODE"),
        alumni_code=_required("ALUMNI_CODE"),
        staff_code=_required("STAFF_CODE"),
    )
    # The code decides the role, so two roles can't share one.
    codes = {settings.fellow_code, settings.alumni_code, settings.staff_code}
    if len(codes) != 3:
        raise RuntimeError("The three invite codes must all be different.")
    return settings
