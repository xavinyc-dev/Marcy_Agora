from urllib.parse import urlsplit

import pytest

from src import auth, db, posts, seed
from src.config import COHORTS, POST_TYPES

TABLES = ("users", "office_items", "contacts", "posts", "replies")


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
    # Covers a lost password, or a first run that stopped before the posts.
    assert "delete demo.db" in out


def test_command_stops_with_a_message_on_other_accounts(command, settings):
    demo = db.connect(str(command / "demo.db"))
    db.init(demo)
    auth.sign_up(demo, settings, first_name="Real", last_name="Person",
                 email="real.person@example.com", password="Sunflower-42!",
                 code=settings.fellow_code, cohort="Telos")
    demo.close()
    with pytest.raises(SystemExit, match="demo.db"):
        seed.main()
