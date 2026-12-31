"""Offices: profile details, skills and interests, contacts and People.

Every function that changes something takes the logged-in person's id, and
every query is limited to that id, so nobody can change another office.
"""

import re
import sqlite3
import unicodedata
from contextlib import contextmanager
from urllib.parse import unquote, urlsplit

from src import auth
from src.cleaning import INVISIBLE, one_line, paragraphs, same_thing_key
from src.config import TRACKS

KINDS = ("can teach", "learning", "working on", "hobby or interest")
MAX_ITEMS = 8

MAX_INTRO = 300
MAX_ASK_ME = 120
MAX_LABEL = 40
MAX_NOTE = 300
MAX_LINK = 200
MAX_CUSTOM = 6  # contacts the person names themselves
MAX_CUSTOM_NAME = 30
MAX_USERNAME = 40

# The contacts everyone is offered.
MAIN_CONTACTS = {"email": "Email", "linkedin": "LinkedIn", "github": "GitHub",
                 "slack": "Slack"}
# Sites we know: where a link must be, and what a profile's path looks like.
# Slack links point to many kinds of page, so only its site is checked.
# We can't visit the link, so this can't prove whose profile it is.
SITES = {
    "linkedin": ("linkedin.com", r"/in/[^/]+/?"),
    "github": ("github.com", r"/[^/]+/?"),
    "slack": ("slack.com", r".*"),
    "instagram": ("instagram.com", r"/[^/]+/?"),
    "steam": ("steamcommunity.com", r"/(id|profiles)/[^/]+/?"),
}
# On these, a subdomain such as gist.github.com is something else.
MAIN_SITE_ONLY = {"github", "instagram", "steam"}
# Pages that sit where a username would but aren't anyone's profile.
NOT_PROFILES = {"accounts", "explore", "features", "join", "login", "logout",
                "marketplace", "p", "reel", "reels", "search", "settings",
                "signup", "stories"}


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


def _site_link(url: str, site: str) -> str:
    """A link that must be somebody's page on a site we know."""
    host, profile = SITES[site]
    url = clean_link(url, host)
    if not url:
        return ""
    parts = urlsplit(url)
    names = [unquote(part).casefold() for part in parts.path.split("/") if part]
    if (not re.fullmatch(profile, parts.path)
            # "%2F" is a hidden "/", which would make one part into several.
            or any("/" in part or "\\" in part for part in names)
            # A browser follows "..", which could leave the profile part.
            or "." in names or ".." in names
            or (site in MAIN_SITE_ONLY
                and parts.hostname not in (host, "www." + host))
            or (site in ("github", "instagram") and names[0] in NOT_PROFILES)):
        raise ValueError("Use the link to your own profile page.")
    return url


def _words(name: str) -> list[str]:
    """"Gìthub page" and "GITHUB page" both become ["github", "page"]."""
    # Built on same_thing_key, so names that would be saved as one look as one.
    parts = unicodedata.normalize("NFKD", same_thing_key(name))
    parts = "".join(c for c in parts if unicodedata.category(c)[0] != "M")
    return re.split(r"[\W_]+", parts)


def _plain_letters(name: str) -> str:
    """"Git-Hub" and "git hub" both become "github"."""
    return "".join(_words(name))


def _site_named_in(name: str) -> str | None:
    """The known site a contact's name mentions, if any."""
    for site in SITES:
        # "steam" hides inside "Esports team", so it must start a word, and
        # "slack" starts "Slackline", so it must be a whole word.
        if site in ("steam", "slack"):
            words = _words(name)
            if site in words or (
                    site == "steam" and any(w.startswith(site) for w in words)):
                return site
        elif site in _plain_letters(name):
            return site
    return None


def _custom_name(name: str) -> str:
    if not name:
        raise ValueError("Give this contact a name, such as Discord.")
    if not _plain_letters(name):
        raise ValueError("The name needs at least one letter or number.")
    if problem := _too_long("contact name", name, MAX_CUSTOM_NAME):
        raise ValueError(problem)
    if _plain_letters(name) in MAIN_CONTACTS:
        # Otherwise any address could be passed off as, say, LinkedIn.
        raise ValueError(f'"{name}" has its own box above.')
    return name


def _custom_value(name: str, value: str) -> str:
    """A web address becomes a link; anything else is a username, as text."""
    # "@" goes first, so that "@https://..." is still checked as a link.
    value = one_line(value).lstrip("@ ")
    if value.lower().startswith(("http://", "https://")):
        # "My GitHub" or "Work LinkedIn" must really go to that site.
        site = _site_named_in(name)
        return _site_link(value, site) if site else clean_link(value)
    if not value:
        raise ValueError("Add a username or link, or clear the name.")
    if problem := _too_long("username", value, MAX_USERNAME):
        raise ValueError(problem)
    return value


def _is_link(value: str) -> bool:
    """Only a well-formed web address is ever shown as a link."""
    if not value.lower().startswith(("http://", "https://")):
        return False
    try:
        return bool(clean_link(value))
    except ValueError:
        return False


def set_contacts(conn: sqlite3.Connection, user_id: int,
                 values: dict[str, str],
                 custom: list[tuple[str, str]] = (), main: str = "") -> None:
    """Replace the person's whole contact list. Bad input changes nothing.

    `values` holds the main four; `custom` holds (name, username or link)
    pairs in form order. `main` is "email", "custom-1" and so on.
    """
    rows, errors = {}, {}  # rows: form key -> (platform, label, label_key, value)
    for platform, value in values.items():
        if platform not in MAIN_CONTACTS:
            errors["main"] = "That contact type isn't supported."
            continue
        label = MAIN_CONTACTS[platform]
        try:
            value = (_clean_email(value) if value.strip() else ""
                     ) if platform == "email" else _site_link(value, platform)
        except ValueError as error:
            errors[platform] = f"{label}: {error}"
            continue
        if value:
            rows[platform] = (platform, label, platform, value)

    used, count = set(), 0
    for number, (name, value) in enumerate(custom, start=1):
        name = one_line(name)
        if not name and not value.strip():
            continue  # an empty pair of boxes
        if count >= MAX_CUSTOM:
            errors["main"] = f"You can add up to {MAX_CUSTOM} contacts of your own."
            break
        count += 1
        field = f"custom_name_{number}"
        try:
            name = _custom_name(name)
            key = same_thing_key(name)
            if key in used:
                raise ValueError(f'You already listed "{name}".')
            used.add(key)
            field = f"custom_value_{number}"
            rows[f"custom-{number}"] = (
                "custom", name, key, _custom_value(name, value))
        except ValueError as error:
            errors[field] = f"{name or 'Additional method'}: {error}"

    if main and main not in rows and not errors:
        errors["main"] = "Fill in the contact you chose as preferred."
    if errors:
        raise Invalid(errors)

    with _one_step(conn):
        conn.execute("DELETE FROM contacts WHERE user_id = ?", (user_id,))
        conn.executemany(
            "INSERT INTO contacts "
            "(user_id, platform, label, label_key, value, is_main) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            [(user_id, *row, key == main) for key, row in rows.items()])


def link_site(url: str) -> str:
    """The site a link goes to, as shown beside its readable text."""
    site = urlsplit(url).hostname or ""
    # Letters outside English are shown encoded ("xn--..."), so that a
    # lookalike, such as a Cyrillic "a", stands out.
    return ".".join(
        part if part.isascii() else "xn--" + part.encode("punycode").decode()
        for part in site.split("."))


def _link_words(contact: dict) -> str:
    platform, label = contact["platform"], contact["label"]
    if platform == "custom":
        return f"Open {label}"
    # A Slack link can point to a channel or message as well as a person.
    if platform == "slack" and not urlsplit(contact["value"]).path.startswith("/team/"):
        return "Slack link"
    return f"{label} profile"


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
        "SELECT platform, label, value, is_main, rowid AS position "
        "FROM contacts WHERE user_id = ? "
        "ORDER BY is_main DESC, rowid", (user_id,)).fetchall()
    items = conn.execute(
        "SELECT id, kind, label, note, link FROM office_items "
        "WHERE user_id = ? ORDER BY id", (user_id,)).fetchall()
    contacts = [dict(c, is_link=_is_link(c["value"])) for c in contacts]
    for contact in contacts:
        if contact["is_link"]:
            contact["words"] = _link_words(contact)
            contact["site"] = link_site(contact["value"])
    return {"user": dict(user), "contacts": contacts,
            "items": [dict(i, site=link_site(i["link"]) if _is_link(i["link"]) else "")
                      for i in items]}


def role_title(role: str, cohort: str | None) -> str:
    """"SWE Fellow" or "DA Fellow"; other roles are just capitalized."""
    if role == "fellow" and cohort in TRACKS:
        return f"{TRACKS[cohort]} Fellow"
    return role.capitalize()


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
