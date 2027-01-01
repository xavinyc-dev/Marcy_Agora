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
    production: bool = False


def _required(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        raise RuntimeError(f"Missing setting {name}. Add it to your .env file.")
    return value


def _secret(name: str, length: int, different: int) -> str:
    """A setting that has to be hard to guess. The value is never printed."""
    value = _required(name)
    if len(value) < length or len(set(value)) < different:
        raise RuntimeError(
            f"{name} is too easy to guess. Use at least {length} characters, "
            "not mostly the same one. Make one with:  python -c "
            '"import secrets; print(secrets.token_urlsafe(32))"')
    return value


def _production() -> bool:
    mode = os.environ.get("APP_ENV", "").strip() or "development"
    # A typo must not quietly leave the protections off.
    if mode not in ("development", "production"):
        raise RuntimeError('APP_ENV must be "development" or "production".')
    return mode == "production"


def load_settings() -> Settings:
    load_dotenv()
    settings = Settings(
        db_path=os.environ.get("DB_PATH") or "agora.db",
        secret_key=_secret("SECRET_KEY", 32, 10),
        fellow_code=_secret("FELLOW_CODE", 12, 6),
        alumni_code=_secret("ALUMNI_CODE", 12, 6),
        staff_code=_secret("STAFF_CODE", 12, 6),
        production=_production(),
    )
    # The code decides the role, so two roles can't share one.
    codes = {settings.fellow_code, settings.alumni_code, settings.staff_code}
    if len(codes) != 3:
        raise RuntimeError("The three invite codes must all be different.")
    return settings
