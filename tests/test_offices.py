"""Offices: profile details, skills and interests, contacts and People."""

import sqlite3
import threading

import pytest

from src import db, offices


def add(conn, user_id, label="Python", kind="can teach", note="", link=""):
    return offices.add_item(conn, user_id, kind=kind, label=label, note=note,
                            link=link)


def profile(**changes):
    return {**dict(first_name="Ana", last_name="Reyes", intro="", ask_me=""),
            **changes}


def items(conn, user_id):
    return offices.get_office(conn, user_id)["items"]


def contacts(conn, user_id):
    return {c["label"].lower(): c["value"]
            for c in offices.get_office(conn, user_id)["contacts"]}


def log_in(client, email="ana.reyes@example.com"):
    client.post("/login", data={"email": email, "password": "Sunflower-42!"})


@pytest.fixture
def ana(make_user):
    return make_user("Ana Reyes")


@pytest.fixture
def ben(make_user):
    return make_user("Ben Okafor", cohort="Telos")


# --- Profile ---

def test_profile_is_saved(conn, ana):
    """Name, introduction and "Ask me about" can be changed."""
    offices.update_profile(conn, ana, **profile(
        first_name="Anna", intro="I like maps.", ask_me="SQL"))
    user = offices.get_office(conn, ana)["user"]
    assert (user["first_name"], user["intro"], user["ask_me"]) == (
        "Anna", "I like maps.", "SQL")


@pytest.mark.parametrize("typed, saved", [
    ("bell hooks", "bell hooks"),
    ("DeShawn", "DeShawn"),
    ("TJ", "TJ"),
    ("  Mary   Jane ", "Mary Jane"),
    ("Jose\u0301", "Jos\u00e9"),
])
def test_edited_names_keep_their_capitals(conn, ana, typed, saved):
    """An edit is tidied for spaces and accents only, never recapitalized."""
    offices.update_profile(conn, ana, **profile(first_name=typed))
    assert offices.get_office(conn, ana)["user"]["first_name"] == saved


def test_old_long_name_stays_until_changed(conn, ana):
    """A migrated name over the limit doesn't block other edits."""
    long_name = "A" * 60
    conn.execute("UPDATE users SET first_name = ? WHERE id = ?", (long_name, ana))
    conn.commit()
    offices.update_profile(conn, ana, **profile(first_name=long_name, intro="Hi"))
    assert offices.get_office(conn, ana)["user"]["intro"] == "Hi"
    with pytest.raises(ValueError, match="41 characters. The limit is 40"):
        offices.update_profile(conn, ana, **profile(first_name="B" * 41))


@pytest.mark.parametrize("changes, message", [
    ({"first_name": " "}, "Please enter your first name"),
    ({"last_name": ""}, "Please enter your last name"),
    ({"first_name": "R2D2"}, "can use letters"),
    ({"intro": "x" * 301}, "introduction is 301 characters. The limit is 300"),
    ({"ask_me": "x" * 121}, "121 characters. The limit is 120"),
])
def test_bad_profile_changes_nothing(conn, ana, changes, message):
    """A refused save leaves every field as it was."""
    before = dict(offices.get_office(conn, ana)["user"])
    with pytest.raises(ValueError, match=message):
        offices.update_profile(conn, ana, **profile(
            **{"intro": "new intro", **changes}))
    assert dict(offices.get_office(conn, ana)["user"]) == before


def test_text_at_the_limit_is_accepted(conn, ana):
    """Line breaks from a browser count as one character each."""
    intro = "x" * 149 + "\r\n" + "y" * 150
    offices.update_profile(conn, ana, **profile(intro=intro, ask_me="z" * 120))
    assert offices.get_office(conn, ana)["user"]["intro"] == intro.replace("\r\n", "\n")


def test_introduction_keeps_its_wording_and_lines(conn, ana):
    """Only hidden control characters and spare blank lines are removed."""
    offices.update_profile(conn, ana, **profile(
        intro="  hi THERE,\r\n\r\n\r\n\r\nI  draw\u202e \x00maps  ",
        ask_me=" sql\n  joins "))
    user = offices.get_office(conn, ana)["user"]
    assert user["intro"] == "hi THERE,\n\nI  draw maps"
    assert user["ask_me"] == "sql joins"


def test_emoji_keep_their_joiners(conn, ana):
    """The invisible joiner inside some emoji is not stripped."""
    family = "\U0001F469\u200d\U0001F4BB"
    offices.update_profile(conn, ana, **profile(intro=family))
    assert offices.get_office(conn, ana)["user"]["intro"] == family


def test_text_with_nothing_visible_is_empty(conn, ana):
    """Blank-looking characters don't count as writing something."""
    offices.update_profile(conn, ana, **profile(
        intro="\u200b\u200b", ask_me="\u3164 \u2800"))
    user = offices.get_office(conn, ana)["user"]
    assert (user["intro"], user["ask_me"]) == ("", "")


# --- Skills and interests ---

def test_add_edit_and_delete(conn, ana):
    """Editing changes the same entry instead of making another."""
    item = add(conn, ana, "Python")
    assert offices.update_item(conn, ana, item, kind="learning", label="SQL",
                               note="Joins", link="https://example.com")
    [saved] = items(conn, ana)
    assert (saved["id"], saved["kind"], saved["label"], saved["note"],
            saved["link"]) == (item, "learning", "SQL", "Joins",
                               "https://example.com")
    assert offices.delete_item(conn, ana, item)
    assert items(conn, ana) == []


def test_saving_an_entry_unchanged_is_allowed(conn, ana):
    """An entry is not a duplicate of itself."""
    item = add(conn, ana, "Python")
    assert offices.update_item(conn, ana, item, kind="can teach",
                               label="PYTHON", note="", link="")
    assert items(conn, ana)[0]["label"] == "PYTHON"


@pytest.mark.parametrize("name", ["iOS", "dbt", "C++", "C#", "R"])
def test_skill_names_keep_their_capitals(conn, ana, name):
    """Names are never recapitalized, and short ones are fine."""
    add(conn, ana, name)
    assert items(conn, ana)[0]["label"] == name


@pytest.mark.parametrize("again", [
    "python", "  PYTHON ", "Py\u200bthon", "\uff30ython"])
def test_duplicates_rejected(conn, ana, again):
    """The same name typed differently is still the same skill."""
    add(conn, ana, "Python")
    with pytest.raises(ValueError, match="already have"):
        add(conn, ana, again, kind="learning")
    assert len(items(conn, ana)) == 1


def test_hidden_characters_leave_no_double_space(conn, ana):
    """Removing one can't leave two spaces, or make a "different" skill."""
    add(conn, ana, "Data \x00 Science")
    assert items(conn, ana)[0]["label"] == "Data Science"
    with pytest.raises(ValueError, match="already have"):
        add(conn, ana, "Data \u200b Science")


def test_renaming_onto_another_entry_changes_nothing(conn, ana):
    """An edit can't create a duplicate either."""
    add(conn, ana, "Python")
    second = add(conn, ana, "SQL")
    with pytest.raises(ValueError, match="already have"):
        offices.update_item(conn, ana, second, kind="learning",
                            label="python", note="new", link="")
    assert offices.get_item(conn, ana, second)["label"] == "SQL"
    assert offices.get_item(conn, ana, second)["note"] == ""


def test_two_people_can_list_the_same_skill(conn, ana, ben):
    """Duplicates are only checked within one office."""
    add(conn, ana, "Python")
    add(conn, ben, "Python")
    assert len(items(conn, ben)) == 1


def test_ninth_item_rejected(conn, ana):
    """Eight entries are saved and the ninth is refused."""
    for number in range(8):
        add(conn, ana, f"Skill {number}")
    with pytest.raises(ValueError, match="up to 8"):
        add(conn, ana, "One more")
    assert len(items(conn, ana)) == 8


@pytest.mark.parametrize("changes, message", [
    ({"label": " "}, "Please enter a name"),
    ({"label": "!!!"}, "needs at least one letter or number"),
    ({"label": "x" * 41}, "41 characters. The limit is 40"),
    ({"note": "x" * 301}, "301 characters. The limit is 300"),
    ({"kind": "expert"}, "Choose a category"),
    ({"link": "javascript:alert(1)"}, "Start the link with https://"),
])
def test_bad_item_is_not_saved(conn, ana, changes, message):
    """Both adding and editing check every field."""
    item = add(conn, ana, "Kept")
    values = {**dict(kind="learning", label="New", note="", link=""), **changes}
    with pytest.raises(ValueError, match=message):
        offices.add_item(conn, ana, **values)
    with pytest.raises(ValueError, match=message):
        offices.update_item(conn, ana, item, **values)
    assert [i["label"] for i in items(conn, ana)] == ["Kept"]


def test_cannot_touch_someone_elses_item(conn, ana, ben):
    """Another person's entry can't be read for editing, changed or deleted."""
    item = add(conn, ana, "Python")
    assert offices.get_item(conn, ben, item) is None
    assert not offices.update_item(conn, ben, item, kind="learning",
                                   label="Mine", note="", link="")
    assert not offices.delete_item(conn, ben, item)
    assert items(conn, ana)[0]["label"] == "Python"


def run_during_insert(settings, first, second, table="office_items", start=""):
    """Run `second` on another connection just as `first` is about to save."""
    errors = []

    def other():
        conn = db.connect(settings.db_path)
        try:
            second(conn)
        except ValueError as error:
            errors.append(str(error))
        finally:
            conn.close()

    thread = threading.Thread(target=other)
    mine = db.connect(settings.db_path)

    def pause(statement):
        if statement.startswith(start or f"INSERT INTO {table}") and not thread.ident:
            thread.start()
            thread.join(0.5)  # long enough to finish, unless it has to wait

    mine.set_trace_callback(pause)
    first(mine)
    thread.join()
    mine.close()
    return errors


def test_two_at_once_cannot_add_a_ninth(conn, settings, ana):
    """The count and the save happen as one step."""
    for number in range(7):
        add(conn, ana, f"Skill {number}")
    errors = run_during_insert(settings, lambda c: add(c, ana, "Eighth"),
                               lambda c: add(c, ana, "Ninth"))
    assert len(items(conn, ana)) == 8
    assert "up to 8" in errors[0]


def test_two_at_once_cannot_add_a_duplicate(conn, settings, ana):
    """A double-click saves one entry and explains the second."""
    errors = run_during_insert(settings, lambda c: add(c, ana, "Python"),
                               lambda c: add(c, ana, "python"))
    assert len(items(conn, ana)) == 1
    assert "already have" in errors[0]


def test_database_itself_refuses_a_duplicate(conn, ana):
    """Even a query that skips the rules can't store the same skill twice."""
    add(conn, ana, "Python")
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO office_items (user_id, kind, label, label_key) "
            "VALUES (?, 'learning', 'Python', 'python')", (ana,))


# --- Links and contacts ---

@pytest.mark.parametrize("link", [
    "javascript:alert(1)", "JaVaScRiPt:alert(1)", "data:text/html,hi",
    "ftp://example.com", "github.com/me", "//github.com/me", "https://",
    "https:///path", "https://me@evil.example", "https://exa mple.com",
    "https://evil.example\\@github.com", "https://github.com:port",
    "https://[bad", "https://evil.example%2f.github.com",
    "https://example.com/" + "a" * 200,
    "https://.", "https://...", "https://.github.com", "https://x..github.com",
])
def test_unsafe_links_rejected(link):
    """Only ordinary web addresses are accepted."""
    with pytest.raises(ValueError):
        offices.clean_link(link)


@pytest.mark.parametrize("platform, link", [
    ("slack", "https://marcy.slack.com/team/U1"),
    ("linkedin", "https://www.linkedin.com/in/ana"),
    ("github", "HTTPS://GitHub.com/ana"),
])
def test_good_links_accepted(conn, ana, platform, link):
    """A platform's own site or a part of it is fine."""
    offices.set_contacts(conn, ana, {platform: link})
    assert contacts(conn, ana) == {platform: link}


@pytest.mark.parametrize("platform, link", [
    ("slack", "https://slack.com.evil.example/x"),
    ("slack", "https://evilslack.com/x"),
    ("linkedin", "https://github.com/ana"),
])
def test_lookalike_sites_rejected(conn, ana, platform, link):
    """A LinkedIn link can't quietly go somewhere else."""
    with pytest.raises(ValueError, match="must be on"):
        offices.set_contacts(conn, ana, {platform: link})


def test_contact_email_and_username(conn, ana):
    """Email lowercases only the domain; a username loses a leading @."""
    offices.set_contacts(conn, ana, {
        "email": " Ana.R@Example.COM ", "github": ""},
        [("Discord", "@Ana_R")])
    assert contacts(conn, ana) == {
        "email": "Ana.R@example.com", "discord": "Ana_R"}


@pytest.mark.parametrize("values, main", [
    ({"email": "not-an-email"}, ""),
    ({"email": "a@b.com?bcc=x@y.com"}, ""),
    ({"email": "ana\u202e@example.com"}, ""),
    ({"email": "ana\x00@example.com"}, ""),
    ({"email": "ana\u200b@example.com"}, ""),
    ({"email": "a%40x.example%2Cb@y.example"}, ""),
    ({"email": "a" * 243 + "@example.com"}, ""),
    ({"myspace": "https://example.com"}, ""),
    ({"github": "https://github.com/a"}, "email"),
])
def test_bad_contacts_change_nothing(conn, ana, values, main):
    """One bad value keeps the earlier list exactly as it was."""
    offices.set_contacts(conn, ana, {}, [("Discord", "kept")], "custom-1")
    with pytest.raises(ValueError):
        offices.set_contacts(conn, ana, {"slack": "https://slack.com/a", **values},
                             main=main)
    assert contacts(conn, ana) == {"discord": "kept"}


def test_only_one_preferred_contact(conn, ana):
    """Choosing a new preferred way replaces the old one."""
    values, custom = {"email": "ana@example.com"}, [("Discord", "ana")]
    offices.set_contacts(conn, ana, values, custom, "custom-1")
    offices.set_contacts(conn, ana, values, custom, "email")
    marked = [c["platform"] for c in offices.get_office(conn, ana)["contacts"]
              if c["is_main"]]
    assert marked == ["email"]


# --- Your own contacts ---

def test_six_of_your_own(conn, ana):
    """Six extra contacts are saved, in order, beside the main ones."""
    custom = [(f"Game {n}", f"ana{n}") for n in range(1, 7)]
    offices.set_contacts(conn, ana, {"email": "a@example.com"}, custom)
    saved = offices.get_office(conn, ana)["contacts"]
    assert [c["label"] for c in saved] == ["Email"] + [n for n, _ in custom]


def test_seventh_of_your_own_rejected(conn, ana):
    with pytest.raises(ValueError, match="up to 6"):
        offices.set_contacts(conn, ana, {}, [(f"G{n}", "a") for n in range(7)])
    assert contacts(conn, ana) == {}


def test_only_real_web_addresses_become_links(conn, ana):
    """Anything else is shown as text, however it looks."""
    offices.set_contacts(conn, ana, {}, [
        ("Portfolio", "https://ana.example.com"),
        ("PlayStation", "Ana_Plays"),
        ("Odd", "javascript:alert(1)")])
    assert [c["is_link"] for c in offices.get_office(conn, ana)["contacts"]] == [
        True, False, False]


@pytest.mark.parametrize("custom, message", [
    ([("Twitch", "")], "Add a username or link"),
    ([("", "ana")], "Give this contact a name"),
    ([("!!!", "ana")], "letter or number"),
    ([("x" * 31, "ana")], "The limit is 30"),
    ([("Twitch", "x" * 41)], "The limit is 40"),
    ([("Twitch", "https://exa mple.com")], "web address"),
    ([("Twitch", "a"), ("  TWITCH ", "b")], "already"),
    ([("LinkedIn", "https://evil.example")], "own box"),
    ([("Linked In", "ana")], "own box"),
    ([("git-hub", "ana")], "own box"),
    ([("E-mail", "ana")], "own box"),
    ([("\uff33lack", "ana")], "own box"),
    ([("Instagram", "https://evil.example/ana")], "must be on instagram.com"),
    ([("Steam", "https://steamcommunity.com/market")], "profile"),
])
def test_bad_custom_contact_changes_nothing(conn, ana, custom, message):
    offices.set_contacts(conn, ana, {}, [("Discord", "kept")])
    with pytest.raises(ValueError, match=message):
        offices.set_contacts(conn, ana, {}, custom)
    assert contacts(conn, ana) == {"discord": "kept"}


@pytest.mark.parametrize("platform, link", [
    ("linkedin", "https://www.linkedin.com/"),
    ("linkedin", "https://www.linkedin.com/company/x"),
    ("linkedin", "https://www.linkedin.com/in/"),
    ("linkedin", "https://www.linkedin.com/redir/redirect?url=https://evil.example"),
    ("linkedin", "https://www.linkedin.com/in/../redir/redirect"),
    ("linkedin", "https://www.linkedin.com/in/%2e%2E/redir"),
    ("github", "https://github.com"),
    ("github", "https://github.com/?tab=x"),
])
def test_links_must_point_to_a_profile(conn, ana, platform, link):
    """The right site is not enough: it has to be somebody's page."""
    with pytest.raises(ValueError, match="profile"):
        offices.set_contacts(conn, ana, {platform: link})


@pytest.mark.parametrize("name, link", [
    ("Instagram", "https://instagram.com/ana/"),
    ("Steam", "https://steamcommunity.com/id/ana"),
    ("steam", "https://steamcommunity.com/profiles/123"),
])
def test_good_custom_profile_links(conn, ana, name, link):
    offices.set_contacts(conn, ana, {}, [(name, link)])
    assert contacts(conn, ana) == {name.lower(): link}


def test_old_contacts_table_keeps_every_contact(tmp_path):
    """Upgrading moves Discord and friends into the person's own contacts."""
    conn = db.connect(str(tmp_path / "old.db"))
    db.init(conn)
    conn.executescript("""
        DROP TABLE contacts;
        CREATE TABLE contacts (
            user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
            platform TEXT NOT NULL, value TEXT NOT NULL,
            is_main INTEGER NOT NULL DEFAULT 0,
            PRIMARY KEY (user_id, platform));
        CREATE UNIQUE INDEX one_main_contact ON contacts(user_id)
            WHERE is_main = 1;
        INSERT INTO users (email, password_hash, first_name, last_name, role)
            VALUES ('a@example.com', 'x', 'Ana', 'Reyes', 'staff');
        INSERT INTO contacts VALUES
            (1, 'github', 'https://github.com/ana', 0),
            (1, 'discord', 'ana_r', 1), (1, 'instagram', 'https://instagram.com/a', 0),
            (1, 'steam', 'https://steamcommunity.com/id/a', 0),
            (1, 'other', 'https://ana.example.com', 0),
            (1, 'email', 'a@example.com', 0),
            (1, 'linkedin', 'https://linkedin.com/in/a', 0),
            (1, 'slack', 'https://slack.com/a', 0);
    """)
    db.init(conn)
    db.init(conn)  # running it again changes nothing
    saved = offices.get_office(conn, 1)["contacts"]
    assert [(c["platform"], c["label"], c["is_main"]) for c in saved] == [
        ("custom", "Discord", 1), ("github", "GitHub", 0),
        ("custom", "Instagram", 0), ("custom", "Steam", 0),
        ("custom", "Other link", 0), ("email", "Email", 0),
        ("linkedin", "LinkedIn", 0), ("slack", "Slack", 0)]
    assert [c["value"] for c in saved][:3] == [
        "ana_r", "https://github.com/ana", "https://instagram.com/a"]
    with pytest.raises(sqlite3.IntegrityError):  # still one preferred only
        conn.execute("UPDATE contacts SET is_main = 1")
    conn.close()


# --- People and privacy ---

def test_office_never_holds_private_account_details(conn, ana):
    """The login email and password hash are never fetched for an office."""
    user = offices.get_office(conn, ana)["user"]
    assert "email" not in user and "password_hash" not in user


def test_unknown_office_is_none(conn):
    assert offices.get_office(conn, 999) is None


def test_people_puts_other_cohorts_first(conn, make_user):
    """Other cohorts first, then everyone else, each by last name."""
    me = make_user("Me Viewer", cohort="Allagi")
    make_user("Sam Adams", cohort="Allagi")
    make_user("Zed Young", cohort="Telos")
    make_user("Bea Cruz", cohort="Artemis")
    make_user("Stu Baker", role="staff", cohort="")
    make_user("Al Ng", role="alumni", cohort="allagi")
    names = [p["last_name"] for p in offices.list_people(conn, me)]
    assert names == ["Cruz", "Young", "Adams", "Baker", "Ng"]


def test_staff_see_people_by_name(conn, make_user):
    """Staff have no cohort, so nobody is "other" to them."""
    staff = make_user("Stu Baker", role="staff", cohort="")
    make_user("Zed Young", cohort="Telos")
    make_user("Sam Adams")
    names = [p["last_name"] for p in offices.list_people(conn, staff)]
    assert names == ["Adams", "Young"]


# --- Ways around the link rules ---

@pytest.mark.parametrize("value", [
    "@https://evil.example/ana", "@ https://evil.example/ana",
    "@@https://evil.example/ana", "@https://github.com@evil.example",
])
def test_an_at_sign_does_not_skip_the_link_checks(conn, ana, value):
    with pytest.raises(ValueError):
        offices.set_contacts(conn, ana, {}, [("Instagram", value)])
    assert contacts(conn, ana) == {}


@pytest.mark.parametrize("value", ["https://", "https://a b", "https://x@evil.example"])
def test_a_badly_formed_saved_address_is_not_made_a_link(conn, ana, value):
    """Old text that was never checked stays plain text."""
    offices.set_contacts(conn, ana, {}, [("Discord", "ana")])
    conn.execute("UPDATE contacts SET value = ?", (value,))
    conn.commit()
    assert offices.get_office(conn, ana)["contacts"][0]["is_link"] is False


@pytest.mark.parametrize("name, link", [
    ("GitHub2", "https://github.com/login/oauth/authorize?client_id=1"),
    ("GitHub2", "https://github.com/a/repo/raw/main/file.zip"),
    ("GitHub2", "https://gist.github.com/x"),
    ("GitHub2", "https://github.com/login"),
    ("Instagram", "https://www.instagram.com/p/abc"),
    ("Instagram", "https://www.instagram.com/accounts/login/"),
    ("Instagram", "https://www.instagram.com/explore"),
    ("Steam", "https://steamcommunity.com/id/ana/inventory"),
    ("My LinkedIn", "https://www.linkedin.com/in/ana/recent-activity"),
])
def test_other_pages_on_a_site_are_not_profiles(conn, ana, name, link):
    with pytest.raises(ValueError, match="profile|must be on"):
        offices.set_contacts(conn, ana, {}, [(name, link)])


@pytest.mark.parametrize("name", [
    "LinkedIn profile", "My GitHub", "LinkedIn.com", "Instagram 2",
    "G\u00ecthub page", "Steam account"])
def test_a_site_name_inside_a_name_brings_its_rule(conn, ana, name):
    with pytest.raises(ValueError, match="must be on"):
        offices.set_contacts(conn, ana, {}, [(name, "https://evil.example/ana")])


def test_a_second_account_on_a_known_site_is_allowed(conn, ana):
    offices.set_contacts(conn, ana, {}, [
        ("Work LinkedIn", "https://uk.linkedin.com/in/ana/"),
        ("School email", "ana@example.com")])
    assert len(contacts(conn, ana)) == 2


def test_one_bad_value_among_six_gives_only_its_own_error(conn, ana):
    custom = [(f"Game {n}", "a") for n in range(6)]
    custom[0] = ("Game 0", "x" * 41)
    with pytest.raises(offices.Invalid) as refused:
        offices.set_contacts(conn, ana, {}, custom)
    assert list(refused.value.errors) == ["custom_value_1"]


@pytest.mark.parametrize("first, second", [
    ("C++", "C#"), ("\u0915\u093e", "\u0915\u0940")])
def test_different_names_are_not_called_duplicates(conn, ana, first, second):
    offices.set_contacts(conn, ana, {}, [(first, "a"), (second, "b")])
    assert len(contacts(conn, ana)) == 2


def test_failed_contacts_upgrade_leaves_the_old_table(tmp_path, monkeypatch):
    conn = db.connect(str(tmp_path / "old.db"))
    db.init(conn)
    conn.executescript("""
        DROP TABLE contacts;
        CREATE TABLE contacts (user_id INTEGER, platform TEXT, value TEXT,
                               is_main INTEGER);
        INSERT INTO contacts VALUES (1, 'discord', 'kept', 0);
    """)
    monkeypatch.setattr(db, "CONTACTS_INDEX", "CREATE nonsense")
    with pytest.raises(sqlite3.OperationalError):
        db.init(conn)
    assert [tuple(r) for r in conn.execute("SELECT * FROM contacts")] == [
        (1, "discord", "kept", 0)]
    conn.close()


@pytest.mark.parametrize("name", [
    "\U0001D406it\U0001D407ub", "Git\u3164Hub"])
@pytest.mark.parametrize("main_box", [{}, {"github": "https://github.com/ana"}])
def test_styled_or_hidden_letters_are_still_github(conn, ana, name, main_box):
    with pytest.raises(ValueError, match="own box"):
        offices.set_contacts(conn, ana, main_box,
                             [(name, "https://evil.example/ana")])


def test_styled_site_name_inside_a_name_brings_its_rule(conn, ana):
    with pytest.raises(ValueError, match="must be on github.com"):
        offices.set_contacts(conn, ana, {}, [
            ("My \U0001D406it\U0001D407ub", "https://evil.example/ana")])


@pytest.mark.parametrize("name", ["Esports team", "Girls team"])
def test_team_is_not_mistaken_for_steam(conn, ana, name):
    offices.set_contacts(conn, ana, {}, [(name, "https://example.com/us")])
    assert contacts(conn, ana) == {name.lower(): "https://example.com/us"}


@pytest.mark.parametrize("platform, link", [
    ("github", "https://github.com/login%2Foauth%2Fauthorize"),
    ("linkedin", "https://www.linkedin.com/in/..%2Fredir"),
    ("github", "https://github.com/a%5Cb"),
])
def test_an_encoded_slash_is_refused(conn, ana, platform, link):
    with pytest.raises(ValueError, match="profile"):
        offices.set_contacts(conn, ana, {platform: link})
