"""Made-up people and posts, so the app has something to show.

Run with:  python -m src.seed
It writes demo.db, never the database named in DB_PATH.

The demo is built in a temporary database in memory, then copied into demo.db
in one transaction: all of it is saved, or none of it. To start over, rename
demo.db and run this again.
"""

import secrets
import sqlite3
import time

from src import auth, db, offices, posts
from src.config import Settings, load_settings

DEMO_DB = "demo.db"
HOUR = 60 * 60

# Parents before children, so every row's owner is there when it is copied.
# A new table that the demo fills must be added here to be copied.
TABLES = ("users", "office_items", "contacts", "posts", "replies")
# Only a finished demo has this table. It is written in the same transaction as
# the data, and its name belongs to the seed, so app upgrades never touch it.
MARKER = "demo_seed"
# A file with any other table belongs to something else.
KNOWN_TABLES = {*TABLES, MARKER, "failed_tries", "sessions",
                "photos",
                "sqlite_sequence"}
START_AGAIN = (f"If you don't need this file, rename {DEMO_DB} to a name you "
               "haven't used, such as demo-old.db, and run this again.")

# Everyone here is invented. example.com is reserved for examples, so neither
# the addresses nor the links can belong to a real person.
# (first, last, role, cohort, intro, ask me about, skills, extra contact)
PEOPLE = [
    ("Juniper", "Vale", "fellow", "Artemis",
     "I like turning messy spreadsheets into one clear chart.",
     "reading a SQL query line by line",
     [("can teach", "SQL", "Joins, grouping and why a count looks wrong."),
      ("learning", "Public speaking", "")],
     ("Discord", "demo-juniper")),
    ("Orion", "Marsh", "fellow", "Artemis",
     "Data analytics fellow and weekend photographer.",
     "night photography",
     [("hobby or interest", "Photography", "Mostly city lights."),
      ("working on", "Transit dashboard", "")],
     ("Portfolio", "https://example.com/orion")),
    ("Marisol", "Quill", "fellow", "Telos",
     "Building small web apps and breaking them on purpose.",
     "Git when it all goes wrong",
     [("can teach", "Git", "Undoing things without panic."),
      ("learning", "Data visualization", "")],
     ("Discord", "demo-marisol")),
    ("Devon", "Harbor", "fellow", "Telos",
     "Front end first, snacks second.",
     "climbing gyms near the office",
     [("hobby or interest", "Climbing", "Beginners welcome."),
      ("working on", "Portfolio site", "")],
     ("Portfolio", "https://example.com/devon")),
    ("Theo", "Brightwater", "fellow", "Allagi",
     "Career changer who enjoys a good whiteboard problem.",
     "practicing mock interviews",
     [("can teach", "Mock interviews", "I bring the questions."),
      ("learning", "Python", "")],
     ("Discord", "demo-theo")),
    ("Priya", "Lantern", "fellow", "Allagi",
     "Curious about accessibility and friendly error messages.",
     "testing with a keyboard only",
     [("can teach", "Accessibility basics", ""),
      ("hobby or interest", "Baking", "I share.")],
     ("Portfolio", "https://example.com/priya")),
    ("Nadia", "Fern", "alumni", "Demo alumni cohort",
     "Finished the program and happy to look over resumes.",
     "the first months on a new team",
     [("can teach", "Resume feedback", ""),
      ("working on", "Mentoring", "")],
     ("Portfolio", "https://example.com/nadia")),
    ("Samuel", "Cobalt", "staff", "",
     "Here to help you find the right person to ask.",
     "career events",
     [("can teach", "Networking", ""),
      ("hobby or interest", "Chess", "")],
     ("Discord", "demo-samuel")),
]

# (hours ago, author, type, topic, title, body, link, replies, solved by)
# People are named by first name. Replies are (author, body).
POSTS = [
    (96, "Theo", "Ask for help", "Data",
     "My SQL join returns every row twice",
     "I'm joining two tables and each person shows up two times. What should "
     "I check first?", "",
     [("Juniper", "Check whether one side has two rows per person. I can walk "
                  "through it with you at lunch.")],
     "Juniper"),
    (72, "Marisol", "Ask for help", "Data",
     "Which chart for change over time?",
     "I have weekly counts for three groups and my bar chart is crowded.", "",
     [("Juniper", "Try one line per group, and label the lines directly."),
      ("Orion", "Seconding lines. Keep the colors easy to tell apart.")],
     "Juniper"),
    (50, "Orion", "Share work", "Projects",
     "First version of my transit dashboard",
     "It shows which stops are busiest. Tell me what is confusing.",
     "https://example.com/transit",
     [("Marisol", "The map is great. The legend is hard to read on a phone.")],
     ""),
    (30, "Nadia", "Share a resource", "Career",
     "A short checklist for your resume",
     "Five things I wish I had checked before applying.",
     "https://example.com/resume-checklist", [], ""),
    (20, "Devon", "Social", "Life and interests",
     "Climbing this weekend?",
     "Beginner friendly gym on Saturday. Reply if you want to come.", "",
     [("Priya", "I'm in, and I will bring snacks."),
      ("Samuel", "Have fun, and stretch first.")],
     ""),
    (3, "Priya", "Ask for help", "Coding",
     "Can someone try my form with only a keyboard?",
     "I think the focus gets lost after an error and I want a second pair of "
     "eyes.", "",
     [("Devon", "I can try it after class today.")],
     ""),
]


def _email(first: str, last: str) -> str:
    return f"{first}.{last}@example.com".lower()


def _new_password() -> str:
    # Digits that can't be read as letters, so the password never happens to
    # spell somebody's name, which sign-up would refuse.
    digits = "".join(secrets.choice("246789") for _ in range(12))
    return f"Campus-{digits}!"


def _already_seeded(conn: sqlite3.Connection) -> bool:
    """True for a finished demo, False if it is safe to fill. Otherwise raises
    ValueError. Only reads, so a refused database is left exactly as it was."""
    tables = {row["name"] for row in conn.execute(
        "SELECT name FROM sqlite_master WHERE type = 'table'")}
    if tables - KNOWN_TABLES:
        raise ValueError(
            "This isn't a Marcy Agora database, so nothing was changed. "
            + START_AGAIN)
    if MARKER in tables and conn.execute(f"SELECT 1 FROM {MARKER}").fetchone():
        return True
    if any(conn.execute(f"SELECT 1 FROM {table} LIMIT 1").fetchone()
           for table in TABLES if table in tables):
        raise ValueError(
            "This database has data but isn't marked as a finished demo, so "
            "nothing was changed. " + START_AGAIN)
    return False


def _build(conn: sqlite3.Connection, settings: Settings) -> str:
    """Make the demo people and posts. Returns their password."""
    password = _new_password()
    ids = {}
    # The app's own functions, so demo data follows the same rules as real data.
    for (first, last, role, cohort, intro, ask_me, skills,
         (contact_name, contact_value)) in PEOPLE:
        user_id = ids[first] = auth.sign_up(
            conn, settings, first_name=first, last_name=last,
            email=_email(first, last), password=password,
            code=getattr(settings, f"{role}_code"), cohort=cohort)
        offices.update_profile(conn, user_id, first_name=first, last_name=last,
                               intro=intro, ask_me=ask_me)
        for kind, label, note in skills:
            offices.add_item(conn, user_id, kind=kind, label=label, note=note)
        offices.set_contacts(
            conn, user_id, {"email": _email(first, last)},
            custom=[(contact_name, contact_value)], main="email")

    now = time.time()
    for (hours, author, type, topic, title, body, link, replies,
         helper) in POSTS:
        posted = now - hours * HOUR
        post_id = posts.create_post(
            conn, ids[author], type=type, title=title, body=body, topic=topic,
            link=link, now=posted)
        for number, (replier, text) in enumerate(replies, start=1):
            posts.add_reply(conn, post_id, ids[replier], text,
                            now=posted + number * HOUR / 2)
        if helper:
            posts.mark_solved(conn, post_id, ids[author], ids[helper],
                              now=posted + 2 * HOUR)
    return password


def _create_missing_tables(source: sqlite3.Connection,
                           target: sqlite3.Connection) -> None:
    """Give the target the app's tables and indexes, one statement at a time,
    so that they are undone too if the transaction fails. (db.init saves as it
    goes, which would leave changes behind.)"""
    existing = {row["name"] for row in
                target.execute("SELECT name FROM sqlite_master")}
    for row in source.execute("SELECT name, sql FROM sqlite_master "
                              "WHERE sql IS NOT NULL "
                              "ORDER BY type = 'index'").fetchall():  # tables first
        if row["name"] not in existing and not row["name"].startswith("sqlite_"):
            target.execute(row["sql"])


def _copy(source: sqlite3.Connection, target: sqlite3.Connection) -> None:
    """Copy every row, keeping its id, so the links between rows still hold.
    Saving is left to the caller's transaction."""
    for table in TABLES:
        for row in source.execute(f"SELECT * FROM {table} ORDER BY rowid"):
            names = row.keys()  # column names from our own tables, never typed
            marks = ", ".join("?" for _ in names)
            target.execute(
                f"INSERT INTO {table} ({', '.join(names)}) VALUES ({marks})",
                tuple(row))


def seed(conn: sqlite3.Connection, settings: Settings) -> str | None:
    """Fill an empty database. Returns the new password, or None if it already
    holds a finished demo. Raises ValueError, changing nothing, for any other
    database with something in it."""
    if _already_seeded(conn):
        return None
    staging = db.connect(":memory:")  # gone as soon as it is closed
    try:
        db.init(staging)
        password = _build(staging, settings)
        with db.one_step(conn):  # one transaction: commit all, or roll back all
            # Look again: something may have been saved while we were building.
            if _already_seeded(conn):
                return None
            _create_missing_tables(staging, conn)
            _copy(staging, conn)
            conn.execute(
                f"CREATE TABLE IF NOT EXISTS {MARKER} (completed_at REAL NOT NULL)")
            conn.execute(f"INSERT INTO {MARKER} VALUES (?)", (time.time(),))
    finally:
        staging.close()
    return password


def main() -> None:
    settings = load_settings()  # for the invite codes in .env
    conn = db.connect(DEMO_DB)  # fixed on purpose: never settings.db_path
    try:
        password = seed(conn, settings)
    except (ValueError, sqlite3.Error) as error:
        raise SystemExit(f"{DEMO_DB}: {error}" + (
            "" if isinstance(error, ValueError) else
            f". Nothing was changed. {START_AGAIN}"))
    finally:
        conn.close()

    if password is None:
        print(f"{DEMO_DB} already holds the finished demo. Nothing was added.\n"
              "The password can't be shown again. If you never saw it, stop the "
              f"demo server,\nrename {DEMO_DB} to a name you haven't used, such "
              "as demo-old.db, and run this again.")
        return
    print(f"Created {len(PEOPLE)} made-up people in {DEMO_DB}.")
    print(f"Password for all of them: {password}")
    print("It is shown only now. Emails:")
    for first, last, role, cohort, *_ in PEOPLE:
        print(f"  {_email(first, last)}  ({cohort or role})")


if __name__ == "__main__":
    main()
