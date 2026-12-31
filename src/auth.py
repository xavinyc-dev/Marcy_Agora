"""Accounts: sign-up, login, password hashing and slowing down guessing."""

import hashlib
import hmac
import os
import re
import sqlite3
import unicodedata

from src.config import COHORTS, Settings

MIN_PASSWORD = 8
MAX_PASSWORD = 128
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

# Words that guessers try first, usually with a number and symbol added.
COMMON_WORDS = {
    "aa", "abc", "abcd", "admin", "agora", "asdf", "autumn", "baseball",
    "changeme", "dragon", "football", "hello", "iloveyou", "letmein", "marcy",
    "marcyagora", "marcylab", "marcylabschool", "monkey", "pass", "password",
    "princess", "qwer", "qwerty", "spring", "summer", "sunshine", "test",
    "welcome", "winter",
} | {cohort.lower() for cohort in COHORTS}
# P@ssw0rd is still "password". A 1 can stand for an i or an l, so try both.
LOOKS_LIKE = [str.maketrans("@$0135", "asoies"), str.maketrans("@$0135", "asoles")]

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


def tidy_name(name: str) -> str:
    """Save the same name the same way, however it was typed."""
    # NFC joins a letter and a separate accent mark into one character.
    name = unicodedata.normalize("NFC", name.strip())
    name = re.sub(" {2,}", " ", name)
    # Mixed capitals (McDonald) are left alone; all one case gets fixed.
    if name.islower() or name.isupper():
        # A capital for the first letter, and for each one after a space,
        # hyphen, apostrophe or period.
        marks = re.escape(NAME_PUNCTUATION)
        name = re.sub(
            f"(^|[{marks}])([^{marks}])",
            lambda found: found[1] + found[2].title(),
            name.lower())
        # Lowercasing a Turkish capital İ leaves a spare dot after the i.
        name = name.replace("i\u0307", "i")
    # Once more, to rejoin that dot with a capital I.
    return unicodedata.normalize("NFC", name)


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


def _simplify(text: str) -> str:
    """Lowercase with accents removed, so "José" and "jose" compare equal."""
    parts = unicodedata.normalize("NFKD", text.lower())
    return "".join(c for c in parts if unicodedata.category(c) != "Mn")


def _is_common(versions: list[str]) -> bool:
    """A listed word, with no more than three other letters around it."""
    for version in versions:
        letters = re.sub(r"[^a-z]", "", version)
        for word in COMMON_WORDS:
            if letters == word or (
                    len(word) >= 4 and word in letters
                    and len(letters) - len(word) <= 3):
                return True
    return False


def check_password_strength(password: str, *, first_name: str,
                            last_name: str, email: str) -> None:
    """Raise a ValueError saying what is wrong with a new password."""
    if len(password) < MIN_PASSWORD:
        raise ValueError(f"Use at least {MIN_PASSWORD} characters for your password.")
    if len(password) > MAX_PASSWORD:
        raise ValueError(f"Your password must be {MAX_PASSWORD} characters or fewer.")

    # Unicode groups starting with P are punctuation and S are symbols.
    missing = [what for what, found in [
        ("a capital letter", any(c.isupper() for c in password)),
        ("a number", any(c.isdecimal() for c in password)),
        ("a symbol", any(unicodedata.category(c)[0] in "PS" for c in password)),
    ] if not found]
    if missing:
        listed = " and ".join(filter(None, [", ".join(missing[:-1]), missing[-1]]))
        raise ValueError(f"Add {listed} to your password.")

    plain = _simplify(password)
    # Also without the ending, so digits added at the end aren't swapped too.
    trimmed = re.sub(r"[^a-z]+$", "", plain)
    versions = [plain] + [text.translate(table)
                          for text in (plain, trimmed) for table in LOOKS_LIKE]
    if _is_common(versions):
        raise ValueError("That password is too common. Choose another.")

    local = email.split("@")[0]
    names = re.split(f"[{re.escape(NAME_PUNCTUATION)}]+", f"{first_name} {last_name}")
    personal = [email, local, "".join(names)] + names + re.split(r"[._+-]+", local)
    for word in personal:
        # Very short words would turn up in passwords by chance.
        simple = _simplify(word)
        if len(simple) >= 3 and any(simple in version for version in versions):
            raise ValueError(f'Your password can\'t contain "{word}", '
                             "which is in your name or email.")


def _check_length(label: str, value: str, limit: int) -> None:
    if len(value) > limit:
        raise ValueError(f"Your {label} must be {limit} characters or fewer.")


def sign_up(conn: sqlite3.Connection, settings: Settings, *, first_name: str,
            last_name: str, email: str, password: str, code: str,
            cohort: str) -> int:
    # The code is checked first: without one, nobody learns anything else.
    role = role_for(settings, code)
    first_name, last_name = tidy_name(first_name), tidy_name(last_name)
    email, cohort = email.strip().lower(), cohort.strip()

    if not first_name:
        raise ValueError("Please enter your first name.")
    if not last_name:
        raise ValueError("Please enter your last name.")
    for label, value, limit in (("first name", first_name, MAX_NAME),
                                ("last name", last_name, MAX_NAME),
                                ("email", email, MAX_EMAIL)):
        _check_length(label, value, limit)
    check_name("first name", first_name)
    check_name("last name", last_name)
    local, _, domain = email.partition("@")
    if not local or "." not in domain or " " in email:
        raise ValueError("Please enter a valid email address.")
    check_password_strength(
        password, first_name=first_name, last_name=last_name, email=email)
    if role == "fellow" and cohort not in COHORTS:
        raise ValueError("Please choose your cohort.")
    if role == "alumni" and not cohort:
        raise ValueError("Please type your cohort.")
    if role == "staff":
        cohort = None
    _check_length("cohort", cohort or "", MAX_COHORT)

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
