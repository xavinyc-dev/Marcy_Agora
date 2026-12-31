"""Offices: profile details, skills and interests, contacts and People.

Every function that changes something takes the logged-in person's id, and
every query is limited to that id, so nobody can change another office.
"""

import sqlite3
import unicodedata
from contextlib import contextmanager
from urllib.parse import urlsplit

from src import auth
from src.cleaning import INVISIBLE, one_line, paragraphs, same_thing_key

KINDS = ("can teach", "learning", "working on", "hobby or interest")
MAX_ITEMS = 8

MAX_INTRO = 300
MAX_ASK_ME = 120
MAX_LABEL = 40
MAX_NOTE = 300
MAX_LINK = 200
MAX_DISCORD = 40

# Platform: the site its link must be on ("" means no rule).
PLATFORMS = {
    "email": "", "linkedin": "linkedin.com", "github": "github.com",
    "slack": "slack.com", "discord": "", "instagram": "instagram.com",
    "steam": "steamcommunity.com", "other": "",
}
PLATFORM_NAMES = {
    "email": "Email", "linkedin": "LinkedIn", "github": "GitHub",
    "slack": "Slack", "discord": "Discord", "instagram": "Instagram",
    "steam": "Steam", "other": "Other link",
}


class Invalid(ValueError):
    """What was wrong, by form field, so each message can sit by its box."""

    def __init__(self, errors: dict[str, str]):
        super().__init__(" ".join(errors.values()))
        self.errors = errors


def _too_long(what: str, value: str, limit: int) -> str:
    if len(value) <= limit:
        return ""
    return f"Your {what} is {len(value)} characters. The limit is {limit}."


@contextmanager
def _one_step(conn: sqlite3.Connection):
    """Read and write with nobody else writing in between."""
    conn.execute("BEGIN IMMEDIATE")  # other writers wait until we finish
    try:
        yield
        conn.commit()
    except BaseException:
        conn.rollback()
        raise


# --- Profile ---

def update_profile(conn: sqlite3.Connection, user_id: int, *, first_name: str,
                   last_name: str, intro: str, ask_me: str) -> None:
    old = conn.execute("SELECT first_name, last_name FROM users WHERE id = ?",
                       (user_id,)).fetchone()
    errors = {}
    names = {"first_name": auth.tidy_spaces(first_name),
             "last_name": auth.tidy_spaces(last_name)}
    for field, name in names.items():
        label = field.replace("_", " ")
        if not name:
            errors[field] = f"Please enter your {label}."
        elif name != old[field]:  # older names are only checked if changed
            if problem := _too_long(label, name, auth.MAX_NAME):
                errors[field] = problem
                continue
            try:
                auth.check_name(label, name)
            except ValueError as error:
                errors[field] = str(error)

    intro, ask_me = paragraphs(intro), one_line(ask_me)
    if problem := _too_long("introduction", intro, MAX_INTRO):
        errors["intro"] = problem
    if problem := _too_long('"Ask me about" line', ask_me, MAX_ASK_ME):
        errors["ask_me"] = problem
    if errors:
        raise Invalid(errors)

    with conn:
        conn.execute(
            "UPDATE users SET first_name = ?, last_name = ?, intro = ?, "
            "ask_me = ? WHERE id = ?",
            (names["first_name"], names["last_name"], intro, ask_me, user_id))


# --- Links and contacts ---

def clean_link(url: str, host: str = "") -> str:
    """An ordinary web address, on `host` if one is given. Blank stays blank."""
    url = url.strip()
    if not url:
        return ""
    if problem := _too_long("link", url, MAX_LINK):
        raise ValueError(problem)
    if not url.lower().startswith(("http://", "https://")):
        raise ValueError("Start the link with https:// (or http://).")
    bad = ValueError("That link doesn't look like a web address.")
    # Browsers read a backslash as "/", which could change where a link goes.
    if "\\" in url or any(c.isspace() or unicodedata.category(c)[0] == "C"
                          for c in url):
        raise bad
    try:
        parts = urlsplit(url)
        parts.port  # raises if the port isn't a number
    except ValueError:
        raise bad
    site = parts.hostname or ""
    # "@" in the address part hides the real site: https://github.com@evil.example
    if not site or "@" in parts.netloc or not all(
            c.isalnum() or c in ".-_" for c in site):
        raise bad
    if not all(site.removesuffix(".").split(".")):  # ".github.com", "a..b"
        raise bad
    if host and not (site.isascii()
                     and (site == host or site.endswith("." + host))):
        raise ValueError(f"That link must be on {host}.")
    return url


def _clean_email(value: str) -> str:
    value = value.strip()
    if problem := _too_long("email", value, auth.MAX_EMAIL):
        raise ValueError(problem)
    local, _, domain = value.partition("@")
    if (not local or "." not in domain or value.count("@") != 1
            # "C" groups are hidden characters; "%" can smuggle in a comma.
            or any(c.isspace() or c in '%?&#<>",;:'
                   or unicodedata.category(c)[0] == "C" for c in value)):
        raise ValueError("Please enter a valid email address.")
    return f"{local}@{domain.lower()}"  # capitals before the @ can matter


def _clean_contact(platform: str, value: str) -> str:
    if platform == "email":
        return _clean_email(value) if value.strip() else ""
    if platform == "discord":
        value = one_line(value).removeprefix("@")
        if problem := _too_long("Discord username", value, MAX_DISCORD):
            raise ValueError(problem)
        return value
    return clean_link(value, PLATFORMS[platform])


def set_contacts(conn: sqlite3.Connection, user_id: int,
                 values: dict[str, str], main: str = "") -> None:
    """Replace the person's whole contact list. Bad input changes nothing."""
    cleaned, errors = {}, {}
    for platform, value in values.items():
        if platform not in PLATFORMS:
            errors["main"] = "That contact type isn't supported."
            continue
        try:
            if tidy := _clean_contact(platform, value):
                cleaned[platform] = tidy
        except ValueError as error:
            errors[platform] = f"{PLATFORM_NAMES[platform]}: {error}"
    if main and main not in cleaned and main not in errors:
        errors["main"] = "Fill in the contact you chose as preferred."
    if errors:
        raise Invalid(errors)

    with _one_step(conn):
        conn.execute("DELETE FROM contacts WHERE user_id = ?", (user_id,))
        conn.executemany(
            "INSERT INTO contacts (user_id, platform, value, is_main) "
            "VALUES (?, ?, ?, ?)",
            [(user_id, platform, value, platform == main)
             for platform, value in cleaned.items()])


# --- Skills and interests ---

def _clean_item(kind: str, label: str, note: str, link: str) -> dict:
    label, note = one_line(label), paragraphs(note)
    errors = {}
    if kind not in KINDS:
        errors["kind"] = "Choose a category from the list."
    if not label:
        errors["label"] = "Please enter a name."
    elif not any(
            unicodedata.category(c)[0] in "LN" and c not in INVISIBLE
            for c in label):
        errors["label"] = "The name needs at least one letter or number."
    elif problem := _too_long("name", label, MAX_LABEL):
        errors["label"] = problem
    if problem := _too_long("description", note, MAX_NOTE):
        errors["note"] = problem
    try:
        link = clean_link(link)
    except ValueError as error:
        errors["link"] = str(error)
    if errors:
        raise Invalid(errors)
    return dict(kind=kind, label=label, key=same_thing_key(label),
                note=note, link=link)


def _duplicate(label: str) -> Invalid:
    return Invalid({"label": f'You already have "{label}". Edit that one instead.'})


def add_item(conn: sqlite3.Connection, user_id: int, *, kind: str, label: str,
             note: str = "", link: str = "") -> int:
    item = _clean_item(kind, label, note, link)
    # Counting and saving are one step, so two quick clicks can't make nine.
    with _one_step(conn):
        count = conn.execute(
            "SELECT COUNT(*) FROM office_items WHERE user_id = ?",
            (user_id,)).fetchone()[0]
        if count >= MAX_ITEMS:
            raise Invalid({"label": f"You can have up to {MAX_ITEMS} skills and "
                                    "interests. Delete one to add another."})
        try:
            cursor = conn.execute(
                "INSERT INTO office_items "
                "(user_id, kind, label, label_key, note, link) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (user_id, item["kind"], item["label"], item["key"],
                 item["note"], item["link"]))
        except sqlite3.IntegrityError:  # the UNIQUE rule on (user_id, label_key)
            raise _duplicate(item["label"])
    return cursor.lastrowid


def get_item(conn: sqlite3.Connection, user_id: int,
             item_id: int) -> sqlite3.Row | None:
    """One of this person's own entries, or None."""
    return conn.execute(
        "SELECT id, kind, label, note, link FROM office_items "
        "WHERE id = ? AND user_id = ?", (item_id, user_id)).fetchone()


def update_item(conn: sqlite3.Connection, user_id: int, item_id: int, *,
                kind: str, label: str, note: str, link: str) -> bool:
    """Change an entry in place. False if it isn't this person's."""
    if get_item(conn, user_id, item_id) is None:
        return False
    item = _clean_item(kind, label, note, link)
    try:
        with conn:
            cursor = conn.execute(
                "UPDATE office_items SET kind = ?, label = ?, label_key = ?, "
                "note = ?, link = ? WHERE id = ? AND user_id = ?",
                (item["kind"], item["label"], item["key"], item["note"],
                 item["link"], item_id, user_id))
    except sqlite3.IntegrityError:
        raise _duplicate(item["label"])
    return cursor.rowcount == 1


def delete_item(conn: sqlite3.Connection, user_id: int, item_id: int) -> bool:
    with conn:
        cursor = conn.execute(
            "DELETE FROM office_items WHERE id = ? AND user_id = ?",
            (item_id, user_id))
    return cursor.rowcount == 1


# --- Viewing ---

def get_office(conn: sqlite3.Connection, user_id: int) -> dict | None:
    """What anyone logged in may see. Never the login email or password hash."""
    user = conn.execute(
        "SELECT id, first_name, last_name, role, cohort, intro, ask_me "
        "FROM users WHERE id = ?", (user_id,)).fetchone()
    if user is None:
        return None
    contacts = conn.execute(
        "SELECT platform, value, is_main FROM contacts WHERE user_id = ? "
        "ORDER BY is_main DESC, rowid", (user_id,)).fetchall()
    items = conn.execute(
        "SELECT id, kind, label, note, link FROM office_items "
        "WHERE user_id = ? ORDER BY id", (user_id,)).fetchall()
    return {"user": dict(user), "contacts": [dict(c) for c in contacts],
            "items": [dict(i) for i in items]}


def _cohort_key(cohort: str | None) -> str:
    return " ".join((cohort or "").split()).casefold()


def list_people(conn: sqlite3.Connection, viewer_id: int) -> list[dict]:
    """Everyone else: other cohorts first, then by last name and first name."""
    mine = conn.execute("SELECT cohort FROM users WHERE id = ?",
                        (viewer_id,)).fetchone()
    mine = _cohort_key(mine["cohort"] if mine else None)
    people = [dict(row) for row in conn.execute(
        "SELECT id, first_name, last_name, role, cohort, ask_me FROM users "
        "WHERE id != ?", (viewer_id,))]

    def order(person):
        theirs = _cohort_key(person["cohort"])
        other = bool(mine and theirs and mine != theirs)
        return (not other, person["last_name"].casefold(),
                person["first_name"].casefold())

    return sorted(people, key=order)
