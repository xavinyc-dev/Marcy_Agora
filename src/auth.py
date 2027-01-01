"""Accounts: sign-up, login, password hashing and slowing down guessing."""

import hashlib
import hmac
import os
import re
import sqlite3
import unicodedata

from src.cleaning import INVISIBLE
from src.config import COHORTS, Settings
from src.db import one_step

MIN_PASSWORD = 8
MAX_PASSWORD = 128
MAX_NAME = 40  # each of first and last name
MAX_EMAIL = 254  # the longest real email address
MAX_COHORT = 40
# How many wrong tries are allowed in WINDOW.
MAX_TRIES = 5  # one email from one address, or invite codes from one address
MAX_PER_EMAIL = 20  # one email, from all addresses together
# All emails from one address. Higher, because a campus shares one address.
MAX_PER_ADDRESS = 50
WINDOW = 15 * 60  # seconds

WRONG_CODE = "That invite code isn't right."

# \u2018 and \u2019 are the curly apostrophes phones type.
NAME_PUNCTUATION = " -'.\u2018\u2019"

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


def tidy_spaces(name: str) -> str:
    """Trim and collapse spaces and save accents one way. Capitals are kept."""
    # NFC joins a letter and a separate accent mark into one character.
    name = unicodedata.normalize("NFC", name.strip())
    return re.sub(" {2,}", " ", name)


def tidy_name(name: str) -> str:
    """Tidy a new name, adding capitals if it was typed all in one case."""
    name = tidy_spaces(name)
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


def login_limits(email: str, address: str) -> dict[str, int]:
    """What one login try counts against, and the most each allows."""
    return {f"login:{email}|{address}": MAX_TRIES,
            f"email:{email}": MAX_PER_EMAIL,
            f"address:{address}": MAX_PER_ADDRESS}


def reserve_try(conn: sqlite3.Connection, limits: dict[str, int],
                now: float) -> list[int] | None:
    """Count a try before checking it, or return None if any limit is reached.

    Counting and saving are one step, so requests sent at the same moment
    can't all get in before the first wrong one is written down.
    """
    with one_step(conn):
        # Old tries no longer count, so clear them out as we go.
        conn.execute("DELETE FROM failed_tries WHERE tried_at <= ?", (now - WINDOW,))
        for key, most in limits.items():
            count = conn.execute("SELECT COUNT(*) FROM failed_tries WHERE key = ?",
                                 (key,)).fetchone()[0]
            if count >= most:
                return None
        return [conn.execute(
            "INSERT INTO failed_tries (key, tried_at) VALUES (?, ?)",
            (key, now)).lastrowid for key in limits]


def forgive(conn: sqlite3.Connection, tries: list[int]) -> None:
    """The try turned out to be right, so it doesn't count."""
    with conn:
        conn.executemany("DELETE FROM failed_tries WHERE rowid = ?",
                         [(row,) for row in tries])
