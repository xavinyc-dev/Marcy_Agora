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
    return {c["platform"]: c["value"]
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


def run_during_insert(settings, first, second):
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
        if statement.startswith("INSERT INTO office_items") and not thread.ident:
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
    ("other", "http://ana.example.com/portfolio?page=1"),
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


def test_contact_email_and_discord(conn, ana):
    """Email lowercases only the domain; Discord loses a leading @."""
    offices.set_contacts(conn, ana, {
        "email": " Ana.R@Example.COM ", "discord": "@Ana_R", "github": ""})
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
    ({"discord": "x" * 41}, ""),
    ({"myspace": "https://example.com"}, ""),
    ({"github": "https://github.com/a"}, "email"),
])
def test_bad_contacts_change_nothing(conn, ana, values, main):
    """One bad value keeps the earlier list exactly as it was."""
    offices.set_contacts(conn, ana, {"discord": "kept"}, "discord")
    with pytest.raises(ValueError):
        offices.set_contacts(conn, ana, {"slack": "https://slack.com/a", **values},
                             main)
    assert contacts(conn, ana) == {"discord": "kept"}


def test_only_one_preferred_contact(conn, ana):
    """Choosing a new preferred way replaces the old one."""
    values = {"email": "ana@example.com", "discord": "ana"}
    offices.set_contacts(conn, ana, values, "discord")
    offices.set_contacts(conn, ana, values, "email")
    marked = [c["platform"] for c in offices.get_office(conn, ana)["contacts"]
              if c["is_main"]]
    assert marked == ["email"]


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
