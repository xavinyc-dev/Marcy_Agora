"""Accounts: sign-up, login, password hashing and slowing down guessing."""

import hashlib
import hmac
import os
import sqlite3
import unicodedata

from src.config import COHORTS, Settings

MIN_PASSWORD = 8
MAX_NAME = 40  # each of first and last name
MAX_EMAIL = 254  # the longest real email address
MAX_COHORT = 40
MAX_TRIES = 5
WINDOW = 15 * 60  # seconds

WRONG_CODE = "That invite code isn't right."

# \u2018 and \u2019 are the curly apostrophes phones type.
NAME_PUNCTUATION = " -'.\u2018\u2019"
# Unicode counts these as letters or accents, but they show nothing.
INVISIBLE = {chr(n) for first, last in [
    (0x034F, 0x034F), (0x115F, 0x1160), (0x17B4, 0x17B5), (0x180B, 0x180F),
    (0x3164, 0x3164), (0xFE00, 0xFE0F), (0xFFA0, 0xFFA0), (0x13441, 0x13442),
    (0xE0100, 0xE01EF),
] for n in range(first, last + 1)}


class WrongCode(ValueError):
    """A bad invite code. Separate so only these count as guesses."""


def _scrypt(password: str, salt: bytes) -> bytes:
    # scrypt is slow and memory-hungry on purpose, to make guessing expensive.
    return hashlib.scrypt(password.encode(), salt=salt, n=2**14, r=8, p=1)


def hash_password(password: str) -> str:
    salt = os.urandom(16)  # random, so equal passwords get different hashes
    return f"{salt.hex()}:{_scrypt(password, salt).hex()}"


def check_password(password: str, stored: str) -> bool:
    salt, expected = stored.split(":")
    actual = _scrypt(password, bytes.fromhex(salt))
    return hmac.compare_digest(actual, bytes.fromhex(expected))


# Checked when an email is unknown, so both kinds of failure take as long.
_NOBODY = hash_password("no account has this password")


def role_for(settings: Settings, code: str) -> str:
    codes = {
        "fellow": settings.fellow_code,
        "alumni": settings.alumni_code,
        "staff": settings.staff_code,
    }
    for role, expected in codes.items():
        if hmac.compare_digest(code.strip().encode(), expected.encode()):
            return role
    raise WrongCode(WRONG_CODE)


def check_name(label: str, name: str) -> None:
    """A name is letters from any language, plus a little punctuation."""
    # Unicode sorts characters into groups: L is a letter, M is an accent mark.
    kinds = [unicodedata.category(c)[0] for c in name]
    allowed = all(
        c in NAME_PUNCTUATION or (kind in "LM" and c not in INVISIBLE)
        for c, kind in zip(name, kinds))
    if not allowed or "L" not in kinds:
        raise ValueError(
            f"Your {label} can use letters, spaces, hyphens, apostrophes "
            "and periods, and needs at least one letter.")


def sign_up(conn: sqlite3.Connection, settings: Settings, *, first_name: str,
            last_name: str, email: str, password: str, code: str,
            cohort: str) -> int:
    # The code is checked first: without one, nobody learns anything else.
    role = role_for(settings, code)
    first_name, last_name = first_name.strip(), last_name.strip()
    email, cohort = email.strip().lower(), cohort.strip()

    if not first_name:
        raise ValueError("Please enter your first name.")
    if not last_name:
        raise ValueError("Please enter your last name.")
    check_name("first name", first_name)
    check_name("last name", last_name)
    local, _, domain = email.partition("@")
    if not local or "." not in domain or " " in email:
        raise ValueError("Please enter a valid email address.")
    if len(password) < MIN_PASSWORD:
        raise ValueError(f"Use at least {MIN_PASSWORD} characters for your password.")
    if role == "fellow" and cohort not in COHORTS:
        raise ValueError("Please choose your cohort.")
    if role == "alumni" and not cohort:
        raise ValueError("Please type your cohort.")
    if role == "staff":
        cohort = None
    for label, value, limit in (("first name", first_name, MAX_NAME),
                                ("last name", last_name, MAX_NAME),
                                ("email", email, MAX_EMAIL),
                                ("cohort", cohort or "", MAX_COHORT)):
        if len(value) > limit:
            raise ValueError(f"Your {label} must be {limit} characters or fewer.")

    try:
        with conn:  # saves on success, undoes on error
            cursor = conn.execute(
                "INSERT INTO users "
                "(email, password_hash, first_name, last_name, role, cohort) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (email, hash_password(password), first_name, last_name,
                 role, cohort),
            )
    except sqlite3.IntegrityError:  # the UNIQUE rule on email
        raise ValueError("That email already has an account. Try logging in.")
    return cursor.lastrowid


def log_in(conn: sqlite3.Connection, email: str, password: str) -> int | None:
    row = conn.execute(
        "SELECT id, password_hash FROM users WHERE email = ?",
        (email.strip().lower(),),
    ).fetchone()
    stored = row["password_hash"] if row else _NOBODY
    matches = check_password(password, stored)
    return row["id"] if row and matches else None


def record_failure(conn: sqlite3.Connection, key: str, now: float) -> None:
    with conn:
        # Old tries no longer count, so clear them out as we go.
        conn.execute("DELETE FROM failed_tries WHERE tried_at <= ?", (now - WINDOW,))
        conn.execute(
            "INSERT INTO failed_tries (key, tried_at) VALUES (?, ?)", (key, now))


def is_blocked(conn: sqlite3.Connection, key: str, now: float) -> bool:
    count = conn.execute(
        "SELECT COUNT(*) FROM failed_tries WHERE key = ? AND tried_at > ?",
        (key, now - WINDOW),
    ).fetchone()[0]
    return count >= MAX_TRIES
