"""Made-up people and posts, so the app has something to show.

Run with:  python -m src.seed
It writes demo.db, never the database named in DB_PATH. To start over, delete
demo.db and run it again.
"""

import secrets
import sqlite3
import time

from src import auth, db, offices, posts
from src.config import Settings, load_settings

DEMO_DB = "demo.db"
HOUR = 60 * 60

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


def seed(conn: sqlite3.Connection, settings: Settings) -> str | None:
    """Fill an empty database. Returns the new password, or None if the demo
    people are already there. Raises ValueError, changing nothing, if the
    database has accounts but not all of the demo ones."""
    existing = {row["email"] for row in conn.execute("SELECT email FROM users")}
    if existing:
        if {_email(person[0], person[1]) for person in PEOPLE} <= existing:
            return None
        raise ValueError(
            f"This database has accounts that aren't the full demo, so nothing "
            f"was changed. If it is an unfinished {DEMO_DB}, delete it and try "
            "again.")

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


def main() -> None:
    settings = load_settings()  # for the invite codes in .env
    conn = db.connect(DEMO_DB)  # fixed on purpose: never settings.db_path
    try:
        db.init(conn)
        password = seed(conn, settings)
    except ValueError as error:
        raise SystemExit(f"{DEMO_DB}: {error}")
    finally:
        conn.close()

    if password is None:
        print(f"{DEMO_DB} already has the demo people. Nothing was added.\n"
              f"If you lost the password or posts are missing, delete {DEMO_DB} "
              "and run this again.")
        return
    print(f"Created {len(PEOPLE)} made-up people in {DEMO_DB}.")
    print(f"Password for all of them: {password}")
    print("It is shown only now. Emails:")
    for first, last, role, cohort, *_ in PEOPLE:
        print(f"  {_email(first, last)}  ({cohort or role})")


if __name__ == "__main__":
    main()
