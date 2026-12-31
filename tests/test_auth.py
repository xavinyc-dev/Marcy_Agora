"""Tests for accounts: sign-up, login and security.

Each test gets its own temporary database (see conftest.py).
"""

import html
import sqlite3

import pytest

from src import posts, auth, config, db


# ----------------------------------------------------------------------
# Helpers: shortcuts the tests share
# ----------------------------------------------------------------------


def sign_up(conn, settings, **changes):
    """Create an account for Ana; a test passes only the fields it changes."""
    fields = dict(
        first_name="Ana",
        last_name="Example",
        email="ana@example.com",
        password="Sunflower-42!",
        code=settings.fellow_code,
        cohort="Allagi",
    )
    fields.update(changes)
    return auth.sign_up(conn, settings, **fields)


def signup_form(settings, **changes):
    """Build the data the sign-up page would send."""
    form = dict(
        first_name="Ana",
        last_name="Example",
        email="ana@example.com",
        password="Sunflower-42!",
        code=settings.fellow_code,
        cohort="Allagi",
    )
    form.update(changes)
    return form


def users(conn):
    """Every saved account, oldest first."""
    return conn.execute("SELECT * FROM users ORDER BY id").fetchall()


# ----------------------------------------------------------------------
# Sign-up: invite codes and roles
# ----------------------------------------------------------------------


@pytest.mark.parametrize("role", ["fellow", "alumni", "staff"])
def test_code_sets_role(conn, settings, role):
    """Each invite code gives its own role."""
    sign_up(conn, settings, code=getattr(settings, f"{role}_code"))
    assert users(conn)[0]["role"] == role


def test_wrong_code_rejected(conn, settings):
    """A wrong code creates no account."""
    with pytest.raises(auth.WrongCode):
        sign_up(conn, settings, code="guess")
    assert users(conn) == []


def test_non_english_code_is_just_wrong(conn, settings):
    """An accented code is rejected normally instead of crashing."""
    with pytest.raises(auth.WrongCode):
        sign_up(conn, settings, code="códe")


def test_role_added_to_form_is_ignored(client, conn, settings):
    """Adding role=staff to the form does not make a fellow into staff."""
    client.post("/signup", data=signup_form(settings, role="staff"))
    assert users(conn)[0]["role"] == "fellow"


# ----------------------------------------------------------------------
# Sign-up: checking what was typed
# ----------------------------------------------------------------------


@pytest.mark.parametrize("field, value, message", [
    ("first_name", "   ", "your first name"),
    ("last_name", "   ", "your last name"),
    ("email", "not-an-email", "valid email")])
def test_blank_name_and_bad_email_rejected(conn, settings, field, value, message):
    """A blank first or last name, or a bad email, is refused."""
    with pytest.raises(ValueError, match=message):
        sign_up(conn, settings, **{field: value})
    assert users(conn) == []


@pytest.mark.parametrize("typed, saved", [
    ("ana", "Ana"),                        # all lowercase
    ("ANA", "Ana"),                        # all uppercase
    ("mary-jane", "Mary-Jane"),            # each part gets a capital
    ("o'neil", "O'Neil"),
    ("o\u2019neil", "O\u2019Neil"),          # the apostrophe phones type
    ("DE LA CRUZ", "De La Cruz"),
    ("j.r.", "J.R."),
    ("ST. JOHN", "St. John"),              # two punctuation marks in a row
    ("\u0130PEK", "\u0130pek"),              # Turkish dotted capital I
    ("AL\u0130", "Ali"),
    ("\u00e9lodie", "\u00c9lodie"),
    ("AnA", "AnA"),                        # mixed capitals are a choice
    ("McDonald", "McDonald"),
    ("de la Cruz", "de la Cruz"),
    ("Mary    Jane", "Mary Jane"),         # extra spaces
    ("Jose\u0301", "Jos\u00e9"),             # accent typed as a separate mark
])
def test_names_are_tidied(conn, settings, typed, saved):
    """Spaces, accents and all-one-case names are saved the same way."""
    sign_up(conn, settings, first_name=typed, last_name=typed)
    row = users(conn)[0]
    assert (row["first_name"], row["last_name"]) == (saved, saved)


def test_realistic_names_are_kept_as_typed(conn, settings):
    """Hyphens, apostrophes and spaces in names are kept."""
    sign_up(conn, settings, first_name=" Mary-Jane ", last_name="O'Neil De La Cruz")
    row = users(conn)[0]
    assert row["first_name"] == "Mary-Jane"
    assert row["last_name"] == "O'Neil De La Cruz"


def test_forty_character_names_are_accepted(conn, settings):
    """A name exactly at the 40-character limit is allowed."""
    assert sign_up(conn, settings, first_name="f" * 40, last_name="l" * 40)


@pytest.mark.parametrize("field, value", [
    ("first_name", "n" * 41),
    ("last_name", "n" * 41),
    ("email", "e" * 243 + "@example.com"),  # 255 characters
    ("cohort", "c" * 41),
])
def test_over_long_input_rejected(conn, settings, field, value):
    """Input one step past a length limit is refused."""
    changes = {"code": settings.alumni_code, field: value}
    with pytest.raises(ValueError, match="characters or fewer"):
        sign_up(conn, settings, **changes)
    assert users(conn) == []


def test_short_password_rejected(conn, settings):
    """A 7-character password is refused and 8 is accepted."""
    with pytest.raises(ValueError, match="at least 8"):
        sign_up(conn, settings, password="Ab1!xyz")
    assert sign_up(conn, settings, password="Ab1!wxyz")


def test_duplicate_email_any_case(conn, settings):
    """One email can't have two accounts, even with different capitals."""
    sign_up(conn, settings, email="Ana@example.com")
    with pytest.raises(ValueError, match="already"):
        sign_up(conn, settings, email="ana@example.com")
    assert len(users(conn)) == 1


@pytest.mark.parametrize("name", [
    "\u200b",           # invisible
    "\u3164",           # a "letter" that looks blank
    "\u202eelpmaxE",    # hidden mark that reverses the text
    "Ana\nStaff",        # line break
    "12345",
    "Ana2",
    "Ana (Staff)",
    "\U0001F525",        # emoji
    "-'.",              # no letter at all
    "Ana\u3164",         # blank character hidden after a real name
    "Ana\u034f",         # invisible joiner: looks exactly like "Ana"
    "Ana\ufe0f",         # invisible variation mark
    "\U00013441",        # blank hieroglyph
])
@pytest.mark.parametrize("field", ["first_name", "last_name"])
def test_names_that_are_not_names_are_rejected(conn, settings, field, name):
    """Invisible text, digits, symbols and line breaks can't be used as a name."""
    with pytest.raises(ValueError, match="name"):
        sign_up(conn, settings, **{field: name})
    assert users(conn) == []


@pytest.mark.parametrize("name", [
    "José", "Jose\u0301", "Zoë", "O\u2019Neil", "\u2018t Hoff", "J.", "Nguyễn", "李", "محمد", "प्रिया",
])
def test_names_from_other_languages_are_accepted(conn, settings, name):
    """Accents, curly apostrophes, initials and non-English letters are allowed."""
    assert sign_up(conn, settings, first_name=name)


@pytest.mark.parametrize("password, message", [
    ("sunflower-42!", "capital letter"),
    ("Sunflower-xx!", "number"),
    ("Sunflower4242", "symbol"),
    ("Sunflower 42", "symbol"),           # a space is not a symbol
    ("Password123!", "too common"),
    ("P@ssw0rd1!", "too common"),        # swapped-in symbols don't help
    ("Qwerty123!", "too common"),
    ("MarcyLab2026!", "too common"),
    ("Xx-ana-2026!", "name or email"),     # first name
    ("Xx-EXAMPLE-1!", "name or email"),    # last name, any capitals
    ("Zz-mango77!", "name or email"),      # part of the email
])
def test_weak_password_rejected(conn, settings, password, message):
    """A password needs a capital, a number and a symbol, and can't be guessable."""
    with pytest.raises(ValueError, match=message):
        sign_up(conn, settings, email="mango.q@example.com", password=password)
    assert users(conn) == []


@pytest.mark.parametrize("password", [
    "Password1!A", "PasswordA1!", "Pass123word!", "@Dmin123!", "$Unshine1!",
    "F00tba11!", "Aa123456!", "Abcd1234!", "Qwer1234!", "Pass1234!",
    "Hello123!", "Spring2026!", "P@ssw0rd12345!@#", "Allagi2026!", "MarcyLabSchool1!",
])
def test_disguised_common_passwords_rejected(conn, settings, password):
    """Extra letters or swapped symbols don't turn a common word into a good one."""
    with pytest.raises(ValueError, match="too common"):
        sign_up(conn, settings, password=password)


def test_long_phrase_containing_a_common_word_is_accepted(conn, settings):
    """A common word inside a much longer password is fine."""
    assert sign_up(conn, settings, password="Winterberry-Fjord-9!")


@pytest.mark.parametrize("first, last, email, password", [
    ("Al", "Li", "al@example.org", "Al@example.org1"),   # the whole email
    ("Li", "Wu", "q@example.org", "LiWu2026!"),          # short names joined
    ("Jos\u00e9", "Test", "q@example.org", "Xx-Jose-9!"),  # accent left off
    ("Nguy\u1ec5n", "Test", "q@example.org", "Xx-Nguyen-9!"),
    ("प्रिया", "Test", "q@example.org", "Xx-प्रिया-9!A"),
    ("Mango", "Test", "q@example.org", "Xx-M@ngo-9!"),   # swapped symbol
])
def test_disguised_name_or_email_rejected(conn, settings, first, last, email, password):
    """The name and email are spotted even when written a little differently."""
    with pytest.raises(ValueError, match="name or email"):
        sign_up(conn, settings, first_name=first, last_name=last,
                email=email, password=password)


def test_very_long_password_rejected(conn, settings):
    """A huge password is refused before any slow work is done on it."""
    with pytest.raises(ValueError, match="128 characters or fewer"):
        sign_up(conn, settings, password="A!a" + "1" * 200)


def test_long_name_is_refused_before_the_password_is_checked(conn, settings):
    """Over-long text is turned away before any slow work is done on it."""
    with pytest.raises(ValueError, match="40 characters or fewer"):
        sign_up(conn, settings, first_name="n" * 41, password="weak")


def test_short_name_typed_with_an_accent_mark_does_not_block(conn, settings):
    """An accent stored separately doesn't make a two-letter name count as three."""
    assert sign_up(conn, settings, first_name="Le\u0302",
                   password="Walnut-Maple-9!")


def test_missing_pieces_are_listed_together(client, settings):
    """One message says everything the password still needs, and keeps the name."""
    response = client.post("/signup", data=signup_form(settings, password="walnutgrove"))
    assert "a capital letter, a number and a symbol" in response.text
    assert 'value="Ana"' in response.text


def test_very_short_names_do_not_block_passwords(conn, settings):
    """A one or two letter name may appear inside a password."""
    assert sign_up(conn, settings, first_name="Al", last_name="Li",
                   email="al@example.org", password="Walnut-Alto-Lime-9!")


# ----------------------------------------------------------------------
# Sign-up: cohorts
# ----------------------------------------------------------------------


def test_unknown_cohort_rejected(conn, settings):
    """A fellow can't choose a cohort that isn't on the list."""
    with pytest.raises(ValueError, match="choose your cohort"):
        sign_up(conn, settings, cohort="Nope")


def test_alumni_type_their_cohort_and_staff_have_none(conn, settings):
    """Alumni must type a cohort; staff are saved without one."""
    sign_up(conn, settings, code=settings.alumni_code, cohort="Cohort 2023")
    sign_up(conn, settings, email="s@example.com", code=settings.staff_code)
    assert [row["cohort"] for row in users(conn)] == ["Cohort 2023", None]
    with pytest.raises(ValueError, match="type your cohort"):
        sign_up(conn, settings, email="b@example.com",
                code=settings.alumni_code, cohort=" ")


def test_alumni_form_field_is_used(client, conn, settings):
    """The alumni cohort box is saved for alumni."""
    client.post("/signup", data=signup_form(
        settings, code=settings.alumni_code, alumni_cohort="Cohort 2023"))
    assert users(conn)[0]["cohort"] == "Cohort 2023"


def test_each_role_uses_its_own_cohort_box(client, conn, settings):
    # A fellow who also typed in the alumni box keeps their dropdown choice.
    """Fellows use the dropdown and alumni use the text box."""
    client.post("/signup", data=signup_form(settings, alumni_cohort="2026"))
    assert [row["cohort"] for row in users(conn)] == ["Allagi"]
    # An alum who only used the fellows' dropdown is asked to type theirs.
    response = client.post("/signup", data=signup_form(
        settings, email="b@example.com", code=settings.alumni_code))
    assert response.status_code == 400
    assert len(users(conn)) == 1


# ----------------------------------------------------------------------
# Login, logout and protected pages
# ----------------------------------------------------------------------


def test_home_requires_login(client):
    """A visitor who isn't logged in is sent to the login page."""
    response = client.get("/")
    assert response.status_code == 303
    assert response.headers["location"] == "/login"


def test_signup_logs_in_and_logout_logs_out(client, settings):
    """Signing up logs you in, and logging out ends that."""
    response = client.post("/signup", data=signup_form(settings))
    assert response.status_code == 303
    home = client.get("/")
    assert home.status_code == 200
    assert "Ana Example" in home.text
    assert "<dd>SWE Fellow</dd>" in home.text
    assert "Allagi" in home.text
    assert client.post("/logout").headers["location"] == "/login"
    assert client.get("/").status_code == 303


def test_login_through_the_page(client, conn, settings):
    """The right email and password log in through the login form."""
    sign_up(conn, settings)
    response = client.post(
        "/login", data={"email": "ana@example.com", "password": "Sunflower-42!"})
    assert response.status_code == 303
    assert response.headers["location"] == "/"
    assert "Ana Example" in client.get("/").text


def test_wrong_password(conn, settings):
    """Only the right email and password pair is accepted."""
    user_id = sign_up(conn, settings)
    assert auth.log_in(conn, "ana@example.com", "wrong-password") is None
    assert auth.log_in(conn, "nobody@example.com", "Sunflower-42!") is None
    assert auth.log_in(conn, " ANA@example.com ", "Sunflower-42!") == user_id


def test_session_of_missing_user_is_logged_out(client, conn, settings):
    """A login for an account that no longer exists stops working."""
    client.post("/signup", data=signup_form(settings))
    conn.execute("DELETE FROM users")
    conn.commit()
    assert client.get("/").status_code == 303


# ----------------------------------------------------------------------
# Security: passwords, guessing and privacy
# ----------------------------------------------------------------------


def test_password_is_hashed(conn, settings):
    """Passwords are never stored as text, and equal ones look different."""
    sign_up(conn, settings)
    sign_up(conn, settings, email="ben@example.com")
    first, second = (row["password_hash"] for row in users(conn))
    assert "Sunflower-42!" not in first
    assert first != second


def test_blocked_after_five_failures(conn):
    """Five wrong tries block, and the block ends after 15 minutes."""
    for _ in range(4):
        auth.record_failure(conn, "login:ana@example.com", 1000)
    assert not auth.is_blocked(conn, "login:ana@example.com", 1001)
    auth.record_failure(conn, "login:ana@example.com", 1000)
    assert auth.is_blocked(conn, "login:ana@example.com", 1001)
    assert not auth.is_blocked(conn, "login:ana@example.com", 1000 + 15 * 60)


def test_blocked_login_rejects_right_password(client, conn, settings):
    """While login is blocked, even the right password is refused."""
    sign_up(conn, settings)
    for _ in range(5):
        client.post("/login", data={"email": "ana@example.com", "password": "no"})
    response = client.post(
        "/login", data={"email": "ANA@example.com", "password": "Sunflower-42!"})
    assert response.status_code == 429
    assert "Too many" in response.text
    assert client.get("/").status_code == 303


def test_blocked_signup_rejects_right_code(client, conn, settings):
    """While sign-up is blocked, even the right code is refused."""
    for _ in range(5):
        client.post("/signup", data=signup_form(settings, code="guess"))
    response = client.post("/signup", data=signup_form(settings))
    assert response.status_code == 429
    assert users(conn) == []


def test_only_wrong_codes_count_as_signup_guesses(client, settings):
    """Ordinary form mistakes don't count towards the block."""
    for _ in range(5):
        client.post("/signup", data=signup_form(settings, password="short"))
    assert client.post("/signup", data=signup_form(settings)).status_code == 303


def test_login_does_not_reveal_who_has_an_account(client, conn, settings):
    """A wrong password and an unknown email give the same page."""
    sign_up(conn, settings)
    known = client.post(
        "/login", data={"email": "ana@example.com", "password": "nope"})
    unknown = client.post(
        "/login", data={"email": "zed@example.com", "password": "nope"})
    assert known.status_code == unknown.status_code == 400
    assert known.text.replace("ana@", "zed@") == unknown.text


def test_over_long_login_email_is_not_stored(client, conn):
    """A huge login email is refused without being saved."""
    response = client.post(
        "/login", data={"email": "e" * 10_000, "password": "nope"})
    assert response.status_code == 400
    assert conn.execute("SELECT COUNT(*) FROM failed_tries").fetchone()[0] == 0


def test_typed_html_is_shown_as_text(client, settings):
    """HTML typed into a text box is displayed, never run."""
    client.post("/signup",
                data=signup_form(
                    settings, code=settings.alumni_code,
                    alumni_cohort="<script>x</script>"))
    home = client.get("/").text
    assert "&lt;script&gt;" in home
    assert "<script>x" not in home


# ----------------------------------------------------------------------
# Messages on the pages
# ----------------------------------------------------------------------


def shown(response):
    """The page's words as a reader sees them, with &#39; turned back into '."""
    return html.unescape(response.text)


def test_wrong_code_message_is_shown(client, settings):
    """A wrong invite code is explained on the sign-up page."""
    response = client.post("/signup", data=signup_form(settings, code="guess"))
    assert response.status_code == 400
    assert "That invite code isn't right." in shown(response)


def test_duplicate_email_message_is_shown(client, conn, settings):
    """A taken email is explained on the page, and the typed name is kept."""
    sign_up(conn, settings)
    response = client.post("/signup", data=signup_form(settings))
    assert response.status_code == 400
    assert "That email already has an account. Try logging in." in shown(response)
    assert 'value="Ana"' in response.text


def test_wrong_login_message_is_shown(client, conn, settings):
    """A failed login says why, without saying which part was wrong."""
    sign_up(conn, settings)
    response = client.post(
        "/login", data={"email": "ana@example.com", "password": "nope"})
    assert "Wrong email or password." in shown(response)


def test_blocked_signup_message_is_shown(client, settings):
    """A paused sign-up tells the person to wait."""
    for _ in range(5):
        client.post("/signup", data=signup_form(settings, code="guess"))
    response = client.post("/signup", data=signup_form(settings))
    assert "Too many wrong tries. Please wait 15 minutes" in shown(response)


def test_empty_form_shows_a_message(client):
    """Sending an empty sign-up form shows an error."""
    response = client.post("/signup", data={})
    assert response.status_code == 400
    assert 'role="alert"' in response.text


def test_failed_signup_keeps_both_names(client, settings):
    """A failed sign-up keeps the names but never the password."""
    response = client.post(
        "/signup", data=signup_form(settings, password="short77"))
    assert response.status_code == 400
    assert 'value="Ana"' in response.text
    assert 'value="Example"' in response.text
    assert "short77" not in response.text


def test_failed_signup_asks_for_code_again(client, settings):
    """A failed sign-up says to enter the code and password again."""
    response = client.post(
        "/signup", data=signup_form(settings, password="short77"))
    assert "enter your invite code and password again" in response.text


@pytest.mark.parametrize("path", ["/signup", "/login"])
def test_page_title_says_there_was_an_error(client, path):
    '''The page title starts with "Error:" only after a failure.'''
    assert "<title>Error:" not in client.get(path).text
    assert "<title>Error:" in client.post(path, data={}).text


def test_unknown_page_is_friendly(client):
    '''An unknown address shows a friendly "Page not found".'''
    response = client.get("/nope")
    assert response.status_code == 404
    assert "Page not found" in response.text


def test_refused_name_is_shown_back_as_text(client, settings):
    """A refused name goes back into the form without becoming HTML."""
    response = client.post("/signup", data=signup_form(
        settings, first_name='"><script>x</script>'))
    assert response.status_code == 400
    assert "<script>x" not in response.text
    assert "&lt;script&gt;" in response.text


# ----------------------------------------------------------------------
# App settings
# ----------------------------------------------------------------------


def set_env(monkeypatch, **values):
    """Set fake settings without reading the real .env file."""
    monkeypatch.setattr(config, "load_dotenv", lambda *a, **k: None)
    env = {"SECRET_KEY": "s", "FELLOW_CODE": "f",
           "ALUMNI_CODE": "a", "STAFF_CODE": "t"}
    env.update(values)
    for name, value in env.items():
        monkeypatch.setenv(name, value)


def test_missing_setting_stops_with_its_name(monkeypatch):
    """The app won't start with a setting missing, and says which."""
    set_env(monkeypatch, STAFF_CODE="")
    with pytest.raises(RuntimeError, match="STAFF_CODE"):
        config.load_settings()


def test_matching_invite_codes_stop_the_app(monkeypatch):
    """The app won't start if two roles share a code."""
    set_env(monkeypatch, STAFF_CODE="f")
    with pytest.raises(RuntimeError, match="different"):
        config.load_settings()


# ----------------------------------------------------------------------
# Database change: one name column becomes first and last
# ----------------------------------------------------------------------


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
    """A database in the old layout, holding three made-up accounts."""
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
    """The columns the change must not touch."""
    return [tuple(row) for row in conn.execute(
        "SELECT id, email, password_hash, role, cohort, intro, ask_me "
        "FROM users ORDER BY id")]


def test_old_accounts_get_first_and_last_names(old_conn):
    """Old names are split and everything else stays the same."""
    before = kept(old_conn)
    db.init(old_conn)
    db.init(old_conn)  # starting the app again changes nothing
    names = [(row["first_name"], row["last_name"]) for row in users(old_conn)]
    assert names == [("Ana", "Example"), ("Ben", ""), ("Cam", "De La Test")]
    assert kept(old_conn) == before
    assert "name" not in users(old_conn)[0].keys()
    assert auth.log_in(old_conn, "ana@example.com", "password123") == 1


def test_the_change_is_saved(old_conn, tmp_path):
    """A second connection can see the new names."""
    db.init(old_conn)
    other = db.connect(str(tmp_path / "old.db"))  # sees only saved changes
    assert users(other)[0]["first_name"] == "Ana"
    other.close()


def test_sign_up_works_after_the_change(old_conn, settings):
    """New accounts can be created in a changed database."""
    db.init(old_conn)
    assert sign_up(old_conn, settings, email="new@example.com") == 4


def test_an_old_account_can_post_after_the_change(old_conn):
    """The new board tables work on a database that already has people."""
    db.init(old_conn)
    post = posts.create_post(old_conn, 1, type="Social", title="Hi",
                             body="Hello", topic="Other", link="")
    posts.add_reply(old_conn, post, 2, "Welcome")
    assert posts.get_post(old_conn, post)["replies"][0]["body"] == "Welcome"


def test_failed_change_leaves_old_table(old_conn):
    """If the change fails partway, the old table stays as it was."""
    old_conn.execute("CREATE TRIGGER stop BEFORE UPDATE ON users "
                     "BEGIN SELECT RAISE(ABORT, 'stopped'); END")
    with pytest.raises(sqlite3.IntegrityError, match="stopped"):
        db.init(old_conn)
    columns = users(old_conn)[0].keys()
    assert "name" in columns and "first_name" not in columns


def test_signup_boxes_never_cut_text_short(client):
    """The server explains a too-long name; the browser must not trim it."""
    page = client.get("/signup").text
    for name in ("first_name", "last_name", "alumni_cohort"):
        box = page.split(f'name="{name}"')[1].split(">")[0]
        assert "maxlength" not in box


def test_board_tables_from_before_gain_the_new_columns(tmp_path):
    """A database made by the last version keeps its rows."""
    conn = db.connect(str(tmp_path / "m3.db"))
    db.init(conn)
    for table, column in db.ADDED_COLUMNS:
        conn.execute(f"ALTER TABLE {table} DROP COLUMN {column[0]}")
    conn.execute("INSERT INTO users (email, password_hash, first_name, last_name, role) "
                 "VALUES ('a@example.com', 'x', 'Ana', 'Test', 'staff')")
    conn.execute("INSERT INTO posts (author_id, type, title, body, topic, created_at) "
                 "VALUES (1, 'Social', 'Kept', 'Body', 'Other', 1)")
    conn.execute("INSERT INTO replies (post_id, author_id, body, created_at) "
                 "VALUES (1, 1, 'Kept reply', 2)")
    conn.commit()
    db.init(conn)
    db.init(conn)  # starting again changes nothing
    row = conn.execute("SELECT * FROM posts").fetchone()
    assert (row["title"], row["deleted_by"], row["deleted_at"]) == ("Kept", None, None)
    reply = conn.execute("SELECT * FROM replies").fetchone()
    assert (reply["body"], reply["deleted_by"], reply["deleted_at"]) == (
        "Kept reply", None, None)
    conn.close()
