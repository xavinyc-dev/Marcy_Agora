import sqlite3
import subprocess
import sys
from pathlib import Path
from urllib.parse import urlsplit

import pytest

from src import auth, db, offices, posts, seed
from src.config import COHORTS, POST_TYPES

TABLES = ("users", "office_items", "contacts", "posts", "replies")
COMPLETE = {"users": 8, "office_items": 16, "contacts": 16, "posts": 6,
            "replies": 7}


@pytest.fixture
def password(conn, settings):
    """Seed the throwaway database and give back the password it made."""
    return seed.seed(conn, settings)


def rows(conn, sql):
    return [dict(row) for row in conn.execute(sql)]


def everything(conn):
    return {table: rows(conn, f"SELECT * FROM {table}") for table in TABLES}


# --- What the demo contains ---

def test_seed_covers_every_role_and_cohort(conn, password):
    people = rows(conn, "SELECT role, cohort, email FROM users")
    assert len(people) >= 8
    assert {p["role"] for p in people} == {"fellow", "alumni", "staff"}
    assert set(COHORTS) <= {p["cohort"] for p in people if p["role"] == "fellow"}
    assert [p["cohort"] for p in people if p["role"] == "alumni"] == [
        "Demo alumni cohort"]
    # example.com is reserved, so no address here can belong to anyone.
    assert all(p["email"].endswith("@example.com") for p in people)


def test_every_office_has_something_to_show(conn, password):
    for person in rows(conn, "SELECT * FROM users"):
        assert person["intro"] and person["ask_me"], person["email"]
        for table in ("office_items", "contacts"):
            assert conn.execute(
                f"SELECT COUNT(*) FROM {table} WHERE user_id = ?",
                (person["id"],)).fetchone()[0], (table, person["email"])


def test_every_post_type_appears_and_there_are_replies(conn, password):
    assert {p["type"] for p in rows(conn, "SELECT type FROM posts")} == set(POST_TYPES)
    assert len(rows(conn, "SELECT id FROM replies")) >= 4


def test_a_solved_request_crosses_cohorts(conn, password):
    helpers = rows(conn, "SELECT DISTINCT helper_id FROM posts "
                         "WHERE helper_id IS NOT NULL")
    assert any(posts.helped_count(conn, h["helper_id"])["other_cohorts"]
               for h in helpers)


def test_a_help_request_is_still_open(conn, password):
    viewer = rows(conn, "SELECT id FROM users")[0]["id"]
    still_open = posts.list_posts(conn, viewer, type="Ask for help")
    assert still_open and still_open[0]["reply_count"]


def test_no_link_leads_to_a_real_persons_page(conn, password):
    contacts = rows(conn, "SELECT platform, value FROM contacts")
    assert {c["platform"] for c in contacts} <= {"email", "custom"}
    assert all(c["value"].endswith("@example.com")
               for c in contacts if c["platform"] == "email")
    links = [c["value"] for c in contacts if "://" in c["value"]]
    for table in ("office_items", "posts"):
        links += [r["link"] for r in rows(conn, f"SELECT link FROM {table}")
                  if r["link"]]
    assert links
    assert {urlsplit(link).hostname for link in links} == {"example.com"}


def test_the_demo_shows_up_on_the_page(client, password):
    client.post("/login", data={"email": "juniper.vale@example.com",
                                "password": password})
    helper = client.get("/board").text.split('href="/office/')[1].split('"')[0]
    assert "Helped 2 people, 2 from other cohorts" in client.get(
        f"/office/{helper}").text
    assert "Climbing this weekend?" in client.get("/board").text
    assert "Which chart for change over time?" in client.get("/archive").text


def test_the_password_logs_in_every_demo_person(conn, password):
    for person in rows(conn, "SELECT id, email FROM users"):
        assert auth.log_in(conn, person["email"], password) == person["id"]


def test_each_new_database_gets_its_own_password(tmp_path, settings):
    made = []
    for name in ("one.db", "two.db"):
        connection = db.connect(str(tmp_path / name))
        db.init(connection)
        made.append(seed.seed(connection, settings))
        connection.close()
    assert made[0] != made[1]


# --- Running it safely ---

def test_seeding_twice_adds_nothing(conn, settings, password):
    before = everything(conn)
    assert seed.seed(conn, settings) is None
    assert everything(conn) == before


def test_accounts_made_afterwards_are_left_alone(conn, settings, password, make_user):
    make_user("Extra Person")
    before = everything(conn)
    assert seed.seed(conn, settings) is None
    assert everything(conn) == before


def test_refuses_a_database_with_other_accounts(conn, settings, make_user):
    make_user("Real Person")
    before = everything(conn)
    with pytest.raises(ValueError, match="demo.db"):
        seed.seed(conn, settings)
    assert everything(conn) == before


# --- The command: python -m src.seed ---

@pytest.fixture
def command(tmp_path, monkeypatch, settings):
    """Run the command in an empty folder, without reading any .env file."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(seed, "load_settings", lambda: settings)
    return tmp_path


def test_command_writes_demo_db_and_not_the_configured_database(
        command, settings, conn, make_user, capsys):
    make_user("Real Person")  # stands in for agora.db, named in settings
    before = everything(conn)

    seed.main()

    assert everything(conn) == before
    demo = db.connect(str(command / "demo.db"))
    password = capsys.readouterr().out.split("Password for all of them: ")[1].split()[0]
    assert auth.log_in(demo, "juniper.vale@example.com", password)
    demo.close()


def test_command_says_so_the_second_time(command, capsys):
    seed.main()
    capsys.readouterr()
    seed.main()
    out = capsys.readouterr().out
    assert "already" in out and "Password for all of them" not in out
    # The way back when the password was never seen.
    assert "rename demo.db" in out


def test_command_stops_with_a_message_on_other_accounts(command, settings):
    demo = db.connect(str(command / "demo.db"))
    db.init(demo)
    auth.sign_up(demo, settings, first_name="Real", last_name="Person",
                 email="real.person@example.com", password="Sunflower-42!",
                 code=settings.fellow_code, cohort="Telos")
    demo.close()
    with pytest.raises(SystemExit, match="demo.db"):
        seed.main()


# --- Interrupted runs: all of the demo is saved, or none of it ---

def counts(conn):
    return {t: conn.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0]
            for t in TABLES}


def snapshot(conn):
    """Every table, its shape and its rows."""
    schema = rows(conn, "SELECT name, sql FROM sqlite_master ORDER BY name")
    return schema, [rows(conn, f'SELECT * FROM "{t["name"]}"')
                    for t in rows(conn, "SELECT name FROM sqlite_master "
                                        "WHERE type = 'table' ORDER BY name")]


def assert_nothing_saved(conn):
    assert counts(conn) == dict.fromkeys(TABLES, 0)
    assert not rows(conn, "SELECT 1 FROM sqlite_master WHERE name = 'demo_seed'")


def assert_complete_after_retry(conn, settings):
    assert seed.seed(conn, settings)
    assert counts(conn) == COMPLETE


@pytest.mark.parametrize("module, name, call", [
    (auth, "sign_up", 4),
    (offices, "update_profile", 2),
    (offices, "add_item", 3),
    (offices, "set_contacts", 8),
    (posts, "create_post", 1),
    (posts, "add_reply", 3),
    (posts, "mark_solved", 2),
])
def test_an_interrupted_run_saves_nothing_and_can_be_retried(
        conn, settings, monkeypatch, module, name, call):
    real, made = getattr(module, name), []

    def stop_partway(*args, **kwargs):
        made.append(1)
        if len(made) == call:
            raise KeyboardInterrupt
        return real(*args, **kwargs)

    with monkeypatch.context() as patched:
        patched.setattr(module, name, stop_partway)
        with pytest.raises(KeyboardInterrupt):
            seed.seed(conn, settings)
    assert_nothing_saved(conn)
    assert_complete_after_retry(conn, settings)


def test_a_failure_during_the_final_copy_rolls_everything_back(conn, settings):
    # Replies are copied last, so everything else has been written by then.
    conn.execute("CREATE TRIGGER fail BEFORE INSERT ON replies "
                 "BEGIN SELECT RAISE(ABORT, 'disk trouble'); END")
    with pytest.raises(sqlite3.IntegrityError, match="disk trouble"):
        seed.seed(conn, settings)
    assert_nothing_saved(conn)
    conn.execute("DROP TRIGGER fail")
    assert_complete_after_retry(conn, settings)


def test_a_process_killed_before_the_commit_saves_nothing(conn, settings):
    script = """
import os, sys
from src import db, seed
from src.config import Settings
copy = seed._copy
def copy_then_die(source, target):
    copy(source, target)
    os._exit(9)  # like a crash: nothing gets to tidy up
seed._copy = copy_then_die
seed.seed(db.connect(sys.argv[1]), Settings(sys.argv[1], "k", "f", "a", "s"))
"""
    done = subprocess.run([sys.executable, "-c", script, settings.db_path],
                          cwd=Path(__file__).parents[1])
    assert done.returncode == 9
    assert_nothing_saved(conn)
    assert_complete_after_retry(conn, settings)


# --- A destination that changes while the demo is being built ---

def after_building(monkeypatch, happen):
    build = seed._build

    def build_then(*args):
        password = build(*args)
        monkeypatch.setattr(seed, "_build", build)
        happen()
        return password

    monkeypatch.setattr(seed, "_build", build_then)


def test_an_account_made_during_the_build_stops_the_copy(
        conn, settings, monkeypatch, make_user):
    after_building(monkeypatch, lambda: make_user("Real Person"))
    with pytest.raises(ValueError, match="demo.db"):
        seed.seed(conn, settings)
    assert counts(conn) == {**dict.fromkeys(TABLES, 0), "users": 1}


def test_another_run_finishing_first_is_not_repeated(conn, settings, monkeypatch):
    def other_run():
        other = db.connect(settings.db_path)
        assert seed.seed(other, settings)
        other.close()

    after_building(monkeypatch, other_run)
    assert seed.seed(conn, settings) is None
    assert counts(conn) == COMPLETE


# --- Databases that must be left exactly as they are ---

def test_an_old_partial_demo_is_refused(conn, settings):
    # What the earlier script left when stopped after the accounts.
    for first, last, role, cohort, *_ in seed.PEOPLE:
        auth.sign_up(conn, settings, first_name=first, last_name=last,
                     email=f"{first}.{last}@example.com", password="Sunflower-42!",
                     code=getattr(settings, f"{role}_code"), cohort=cohort)
    before = snapshot(conn)
    with pytest.raises(ValueError, match="demo.db"):
        seed.seed(conn, settings)
    assert snapshot(conn) == before


@pytest.mark.parametrize("script", [
    # Some other program's database, even one with a version number set.
    "CREATE TABLE recipes (title TEXT); PRAGMA user_version = 1;",
    # An old version of this app's accounts: refused before any upgrade.
    "CREATE TABLE users (id INTEGER PRIMARY KEY, email TEXT, name TEXT);"
    "INSERT INTO users VALUES (1, 'real@example.com', 'Real Person');",
])
def test_other_databases_are_not_even_upgraded(tmp_path, settings, script):
    other = db.connect(str(tmp_path / "other.db"))
    other.executescript(script)
    before = snapshot(other)
    with pytest.raises(ValueError):
        seed.seed(other, settings)
    assert snapshot(other) == before
    other.close()


def test_command_explains_a_file_that_is_not_a_database(command):
    (command / "demo.db").write_text("shopping list, not a database " * 20)
    before = (command / "demo.db").read_bytes()
    with pytest.raises(SystemExit, match="demo.db"):
        seed.main()
    assert (command / "demo.db").read_bytes() == before


# --- The copy keeps everyone connected to their own things ---

def seed_last(first):
    return [person[1] for person in seed.PEOPLE if person[0] == first][0]


def test_ids_and_links_between_rows_survive_the_copy(conn, password):
    assert rows(conn, "PRAGMA foreign_key_check") == []
    people = {r["id"]: r["first_name"] for r in rows(conn, "SELECT * FROM users")}
    assert list(people.values()) == [person[0] for person in seed.PEOPLE]
    saved = {r["title"]: r for r in rows(conn, "SELECT * FROM posts")}
    for _, author, _, _, title, _, _, replies, helper in seed.POSTS:
        post = saved[title]
        assert people[post["author_id"]] == author
        assert people.get(post["helper_id"], "") == helper
        found = conn.execute("SELECT author_id, body FROM replies "
                             "WHERE post_id = ? ORDER BY id", (post["id"],))
        assert [(people[r["author_id"]], r["body"]) for r in found] == replies
    for first, *_, skills, contact in seed.PEOPLE:
        owner = [i for i, name in people.items() if name == first][0]
        items = conn.execute("SELECT label FROM office_items WHERE user_id = ? "
                             "ORDER BY id", (owner,))
        assert [r["label"] for r in items] == [skill[1] for skill in skills]
        shown = conn.execute("SELECT label, value FROM contacts "
                             "WHERE user_id = ? ORDER BY rowid", (owner,))
        email = f"{first}.{seed_last(first)}@example.com".lower()
        assert [tuple(r) for r in shown] == [("Email", email), contact]


# --- The structure of a database is only changed along with its data ---

# Empty tables with this app's names but not its columns.
LOOKALIKE = ("CREATE TABLE users (id INTEGER PRIMARY KEY, name TEXT);"
             "CREATE TABLE posts (id INTEGER PRIMARY KEY, title TEXT);")


@pytest.mark.parametrize("script", [
    LOOKALIKE, LOOKALIKE + "CREATE TABLE recipes (title TEXT);"])
def test_a_refused_or_failed_run_leaves_the_structure_alone(
        tmp_path, settings, script):
    other = db.connect(str(tmp_path / "other.db"))
    other.executescript(script)
    before = snapshot(other)
    with pytest.raises((ValueError, sqlite3.Error)):
        seed.seed(other, settings)
    assert snapshot(other) == before
    other.close()


@pytest.mark.parametrize("script", [
    LOOKALIKE, "CREATE TABLE recipes (title TEXT);"])
def test_a_file_that_changes_during_the_build_is_left_alone(
        tmp_path, settings, monkeypatch, script):
    other = db.connect(str(tmp_path / "other.db"))
    changed = []

    def appear():
        other.executescript(script)
        changed.append(snapshot(other))

    after_building(monkeypatch, appear)
    with pytest.raises((ValueError, sqlite3.Error)):
        seed.seed(other, settings)
    assert snapshot(other) == changed[0]
    other.close()


def test_a_failed_copy_into_a_new_file_leaves_it_empty(
        tmp_path, settings, monkeypatch):
    new = db.connect(str(tmp_path / "new.db"))

    def fail(source, target):
        raise KeyboardInterrupt

    with monkeypatch.context() as patched:
        patched.setattr(seed, "_copy", fail)
        with pytest.raises(KeyboardInterrupt):
            seed.seed(new, settings)
    assert snapshot(new) == ([], [])
    assert seed.seed(new, settings)
    assert counts(new) == COMPLETE
    new.close()


def test_the_demo_database_has_the_same_structure_as_the_apps(
        tmp_path, settings, conn):
    new = db.connect(str(tmp_path / "new.db"))
    seed.seed(new, settings)
    names = "SELECT type, name FROM sqlite_master WHERE name != 'demo_seed' ORDER BY name"
    assert rows(new, names) == rows(conn, names)
    new.close()
