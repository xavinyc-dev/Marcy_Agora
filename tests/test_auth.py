import sqlite3

import pytest

from src import auth, config, db


def sign_up(conn, settings, **changes):
    fields = dict(
        first_name="Ana",
        last_name="Example",
        email="ana@example.com",
        password="password123",
        code=settings.fellow_code,
        cohort="Allagi",
    )
    fields.update(changes)
    return auth.sign_up(conn, settings, **fields)


def signup_form(settings, **changes):
    form = dict(
        first_name="Ana",
        last_name="Example",
        email="ana@example.com",
        password="password123",
        code=settings.fellow_code,
        cohort="Allagi",
    )
    form.update(changes)
    return form


def users(conn):
    return conn.execute("SELECT * FROM users ORDER BY id").fetchall()


def test_home_requires_login(client):
    response = client.get("/")
    assert response.status_code == 303
    assert response.headers["location"] == "/login"


@pytest.mark.parametrize("role", ["fellow", "alumni", "staff"])
def test_code_sets_role(conn, settings, role):
    sign_up(conn, settings, code=getattr(settings, f"{role}_code"))
    assert users(conn)[0]["role"] == role


def test_wrong_code_rejected(conn, settings):
    with pytest.raises(auth.WrongCode):
        sign_up(conn, settings, code="guess")
    assert users(conn) == []


def test_non_english_code_is_just_wrong(conn, settings):
    with pytest.raises(auth.WrongCode):
        sign_up(conn, settings, code="códe")


def test_password_is_hashed(conn, settings):
    sign_up(conn, settings)
    sign_up(conn, settings, email="ben@example.com")
    first, second = (row["password_hash"] for row in users(conn))
    assert "password123" not in first
    assert first != second


def test_duplicate_email_any_case(conn, settings):
    sign_up(conn, settings, email="Ana@example.com")
    with pytest.raises(ValueError, match="already"):
        sign_up(conn, settings, email="ana@example.com")
    assert len(users(conn)) == 1


def test_short_password_rejected(conn, settings):
    with pytest.raises(ValueError, match="at least 8"):
        sign_up(conn, settings, password="1234567")
    assert sign_up(conn, settings, password="12345678")


@pytest.mark.parametrize("field, value, message", [
    ("first_name", "   ", "your first name"),
    ("last_name", "   ", "your last name"),
    ("email", "not-an-email", "valid email")])
def test_blank_name_and_bad_email_rejected(conn, settings, field, value, message):
    with pytest.raises(ValueError, match=message):
        sign_up(conn, settings, **{field: value})
    assert users(conn) == []


def test_unknown_cohort_rejected(conn, settings):
    with pytest.raises(ValueError, match="choose your cohort"):
        sign_up(conn, settings, cohort="Nope")


def test_alumni_type_their_cohort_and_staff_have_none(conn, settings):
    sign_up(conn, settings, code=settings.alumni_code, cohort="Cohort 2023")
    sign_up(conn, settings, email="s@example.com", code=settings.staff_code)
    assert [row["cohort"] for row in users(conn)] == ["Cohort 2023", None]
    with pytest.raises(ValueError, match="type your cohort"):
        sign_up(conn, settings, email="b@example.com",
                code=settings.alumni_code, cohort=" ")


def test_wrong_password(conn, settings):
    user_id = sign_up(conn, settings)
    assert auth.log_in(conn, "ana@example.com", "wrong-password") is None
    assert auth.log_in(conn, "nobody@example.com", "password123") is None
    assert auth.log_in(conn, " ANA@example.com ", "password123") == user_id


def test_blocked_after_five_failures(conn):
    for _ in range(4):
        auth.record_failure(conn, "login:ana@example.com", 1000)
    assert not auth.is_blocked(conn, "login:ana@example.com", 1001)
    auth.record_failure(conn, "login:ana@example.com", 1000)
    assert auth.is_blocked(conn, "login:ana@example.com", 1001)
    assert not auth.is_blocked(conn, "login:ana@example.com", 1000 + 15 * 60)


def test_blocked_login_rejects_right_password(client, conn, settings):
    sign_up(conn, settings)
    for _ in range(5):
        client.post("/login", data={"email": "ana@example.com", "password": "no"})
    response = client.post(
        "/login", data={"email": "ANA@example.com", "password": "password123"})
    assert response.status_code == 429
    assert "Too many" in response.text
    assert client.get("/").status_code == 303


def test_blocked_signup_rejects_right_code(client, conn, settings):
    for _ in range(5):
        client.post("/signup", data=signup_form(settings, code="guess"))
    response = client.post("/signup", data=signup_form(settings))
    assert response.status_code == 429
    assert users(conn) == []


def test_login_does_not_reveal_who_has_an_account(client, conn, settings):
    sign_up(conn, settings)
    known = client.post(
        "/login", data={"email": "ana@example.com", "password": "nope"})
    unknown = client.post(
        "/login", data={"email": "zed@example.com", "password": "nope"})
    assert known.status_code == unknown.status_code == 400
    assert known.text.replace("ana@", "zed@") == unknown.text


def test_failed_signup_keeps_both_names(client, settings):
    response = client.post(
        "/signup", data=signup_form(settings, password="short77"))
    assert response.status_code == 400
    assert 'value="Ana"' in response.text
    assert 'value="Example"' in response.text
    assert "short77" not in response.text


def test_empty_form_shows_a_message(client):
    response = client.post("/signup", data={})
    assert response.status_code == 400
    assert 'role="alert"' in response.text


def test_signup_logs_in_and_logout_logs_out(client, settings):
    response = client.post("/signup", data=signup_form(settings))
    assert response.status_code == 303
    home = client.get("/")
    assert home.status_code == 200
    assert "Ana Example" in home.text
    assert "<dd>Fellow</dd>" in home.text
    assert "Allagi" in home.text
    assert client.post("/logout").headers["location"] == "/login"
    assert client.get("/").status_code == 303


def test_role_added_to_form_is_ignored(client, conn, settings):
    client.post("/signup", data=signup_form(settings, role="staff"))
    assert users(conn)[0]["role"] == "fellow"


def test_alumni_form_field_is_used(client, conn, settings):
    client.post("/signup", data=signup_form(
        settings, code=settings.alumni_code, alumni_cohort="Cohort 2023"))
    assert users(conn)[0]["cohort"] == "Cohort 2023"


def test_session_of_missing_user_is_logged_out(client, conn, settings):
    client.post("/signup", data=signup_form(settings))
    conn.execute("DELETE FROM users")
    conn.commit()
    assert client.get("/").status_code == 303


def test_unknown_page_is_friendly(client):
    response = client.get("/nope")
    assert response.status_code == 404
    assert "Page not found" in response.text


def set_env(monkeypatch, **values):
    monkeypatch.setattr(config, "load_dotenv", lambda *a, **k: None)
    env = {"SECRET_KEY": "s", "FELLOW_CODE": "f",
           "ALUMNI_CODE": "a", "STAFF_CODE": "t"}
    env.update(values)
    for name, value in env.items():
        monkeypatch.setenv(name, value)


def test_missing_setting_stops_with_its_name(monkeypatch):
    set_env(monkeypatch, STAFF_CODE="")
    with pytest.raises(RuntimeError, match="STAFF_CODE"):
        config.load_settings()


def test_matching_invite_codes_stop_the_app(monkeypatch):
    set_env(monkeypatch, STAFF_CODE="f")
    with pytest.raises(RuntimeError, match="different"):
        config.load_settings()


def test_login_through_the_page(client, conn, settings):
    sign_up(conn, settings)
    response = client.post(
        "/login", data={"email": "ana@example.com", "password": "password123"})
    assert response.status_code == 303
    assert response.headers["location"] == "/"
    assert "Ana Example" in client.get("/").text


def test_only_wrong_codes_count_as_signup_guesses(client, settings):
    for _ in range(5):
        client.post("/signup", data=signup_form(settings, password="short"))
    assert client.post("/signup", data=signup_form(settings)).status_code == 303


def test_each_role_uses_its_own_cohort_box(client, conn, settings):
    # A fellow who also typed in the alumni box keeps their dropdown choice.
    client.post("/signup", data=signup_form(settings, alumni_cohort="2026"))
    assert [row["cohort"] for row in users(conn)] == ["Allagi"]
    # An alum who only used the fellows' dropdown is asked to type theirs.
    response = client.post("/signup", data=signup_form(
        settings, email="b@example.com", code=settings.alumni_code))
    assert response.status_code == 400
    assert len(users(conn)) == 1


@pytest.mark.parametrize("field, value", [
    ("first_name", "n" * 41),
    ("last_name", "n" * 41),
    ("email", "e" * 243 + "@example.com"),  # 255 characters
    ("cohort", "c" * 41),
])
def test_over_long_input_rejected(conn, settings, field, value):
    changes = {"code": settings.alumni_code, field: value}
    with pytest.raises(ValueError, match="characters or fewer"):
        sign_up(conn, settings, **changes)
    assert users(conn) == []


def test_over_long_login_email_is_not_stored(client, conn):
    response = client.post(
        "/login", data={"email": "e" * 10_000, "password": "nope"})
    assert response.status_code == 400
    assert conn.execute("SELECT COUNT(*) FROM failed_tries").fetchone()[0] == 0


def test_typed_html_is_shown_as_text(client, settings):
    client.post("/signup", data=signup_form(settings, first_name="<script>x</script>"))
    home = client.get("/").text
    assert "&lt;script&gt;" in home
    assert "<script>x" not in home


def test_failed_signup_asks_for_code_again(client, settings):
    response = client.post(
        "/signup", data=signup_form(settings, password="short77"))
    assert "enter your invite code and password again" in response.text


@pytest.mark.parametrize("path", ["/signup", "/login"])
def test_page_title_says_there_was_an_error(client, path):
    assert "<title>Error:" not in client.get(path).text
    assert "<title>Error:" in client.post(path, data={}).text


def test_realistic_names_are_kept_as_typed(conn, settings):
    sign_up(conn, settings, first_name=" Mary-Jane ", last_name="O'Neil De La Cruz")
    row = users(conn)[0]
    assert (row["first_name"], row["last_name"]) == ("Mary-Jane", "O'Neil De La Cruz")


def test_forty_character_names_are_accepted(conn, settings):
    assert sign_up(conn, settings, first_name="f" * 40, last_name="l" * 40)


# The users table as it was before first and last names.
OLD_USERS = """
CREATE TABLE users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    email         TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    name          TEXT NOT NULL,
    role          TEXT NOT NULL CHECK (role IN ('fellow', 'alumni', 'staff')),
    cohort        TEXT,
    intro         TEXT NOT NULL DEFAULT '',
    ask_me        TEXT NOT NULL DEFAULT ''
);
"""


@pytest.fixture
def old_conn(tmp_path):
    connection = db.connect(str(tmp_path / "old.db"))
    connection.executescript(OLD_USERS)
    stored = auth.hash_password("password123")
    for email, name, role, cohort in [
        ("ana@example.com", "Ana Example", "fellow", "Allagi"),
        ("ben@example.com", "Ben", "staff", None),
        ("cam@example.com", "Cam  De La Test", "alumni", "Cohort 2023"),
    ]:
        connection.execute(
            "INSERT INTO users (email, password_hash, name, role, cohort, intro) "
            "VALUES (?, ?, ?, ?, ?, 'hi')", (email, stored, name, role, cohort))
    connection.commit()
    yield connection
    connection.close()


def kept(conn):
    return [tuple(row) for row in conn.execute(
        "SELECT id, email, password_hash, role, cohort, intro, ask_me "
        "FROM users ORDER BY id")]


def test_old_accounts_get_first_and_last_names(old_conn):
    before = kept(old_conn)
    db.init(old_conn)
    db.init(old_conn)  # starting the app again changes nothing
    names = [(row["first_name"], row["last_name"]) for row in users(old_conn)]
    assert names == [("Ana", "Example"), ("Ben", ""), ("Cam", "De La Test")]
    assert kept(old_conn) == before
    assert "name" not in users(old_conn)[0].keys()
    assert auth.log_in(old_conn, "ana@example.com", "password123") == 1


def test_the_change_is_saved(old_conn, tmp_path):
    db.init(old_conn)
    other = db.connect(str(tmp_path / "old.db"))  # sees only saved changes
    assert users(other)[0]["first_name"] == "Ana"
    other.close()


def test_sign_up_works_after_the_change(old_conn, settings):
    db.init(old_conn)
    assert sign_up(old_conn, settings, email="new@example.com") == 4


def test_failed_change_leaves_old_table(old_conn):
    old_conn.execute("CREATE TRIGGER stop BEFORE UPDATE ON users "
                     "BEGIN SELECT RAISE(ABORT, 'stopped'); END")
    with pytest.raises(sqlite3.IntegrityError, match="stopped"):
        db.init(old_conn)
    columns = users(old_conn)[0].keys()
    assert "name" in columns and "first_name" not in columns
