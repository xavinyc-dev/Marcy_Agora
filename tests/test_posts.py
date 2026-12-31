"""The Post Board rules: posting, replying, filtering and removing."""

import sqlite3

import pytest

from src import db, posts
from src.config import TOPICS
from tests.test_offices import run_during_insert


def new_post(conn, author, now=1000.0, **changes):
    values = dict(type="Social", title="Lunch", body="Who is in?",
                  topic="Life and interests", link="")
    return posts.create_post(conn, author, now=now, **{**values, **changes})


def titles(found):
    return [post["title"] for post in found]


@pytest.fixture
def ana(make_user):
    return make_user("Ana Reyes", cohort="Allagi")


@pytest.fixture
def ben(make_user):
    return make_user("Ben Okafor", cohort="Telos")


@pytest.fixture
def staff(make_user):
    return make_user("Sam Staff", role="staff", cohort="")


@pytest.mark.parametrize("kind", [
    "Ask for help", "Share work", "Share a resource", "Social"])
def test_each_post_type_is_saved_with_its_author(conn, ana, kind):
    post = posts.get_post(conn, new_post(conn, ana, type=kind))
    assert (post["type"], post["author_id"], post["first_name"],
            post["cohort"], post["replies"]) == (kind, ana, "Ana", "Allagi", [])


@pytest.mark.parametrize("changes, message", [
    ({"title": "   "}, "Please enter a title"),
    ({"title": "\u200b\u3164"}, "Please enter a title"),
    ({"body": " \n "}, "Please write your post"),
    ({"title": "t" * 101}, "101 characters. The limit is 100"),
    ({"body": "b" * 2001}, "2001 characters. The limit is 2000"),
    ({"type": "Rant"}, "Choose a post type"),
    ({"topic": "Gossip"}, "Choose a topic"),
    ({"link": "javascript:alert(1)"}, "Start the link with https://"),
])
def test_bad_post_is_not_saved(conn, ana, changes, message):
    with pytest.raises(ValueError, match=message):
        new_post(conn, ana, **changes)
    assert posts.list_posts(conn, ana) == []


def test_text_is_cleaned_but_not_rewritten(conn, ana):
    post = posts.get_post(conn, new_post(
        conn, ana, title="  iOS   help\u202e ", body="Line one\r\n\r\nLINE two "))
    assert (post["title"], post["body"]) == ("iOS help", "Line one\n\nLINE two")


def test_same_post_sent_twice_is_saved_once(conn, ana, ben):
    first = new_post(conn, ana, now=1000)
    assert new_post(conn, ana, now=1030) == first
    assert new_post(conn, ben, now=1030) != first  # someone else's is separate
    assert new_post(conn, ana, now=1061) != first  # a minute later is new
    assert len(posts.list_posts(conn, ana)) == 3


def test_newest_first(conn, ana):
    new_post(conn, ana, now=1, title="old")
    new_post(conn, ana, now=2, title="new")
    assert titles(posts.list_posts(conn, ana)) == ["new", "old"]


def test_type_and_topic_filters(conn, ana):
    new_post(conn, ana, title="help", type="Ask for help", topic="Coding")
    new_post(conn, ana, title="work", type="Share work", topic="Data")
    assert titles(posts.list_posts(conn, ana, type="Ask for help")) == ["help"]
    assert titles(posts.list_posts(conn, ana, topic="Data")) == ["work"]
    assert posts.list_posts(conn, ana, type="Share work", topic="Coding") == []


def test_other_cohorts_filter(conn, make_user, ana, ben, staff):
    """Not your own cohort, and not staff, who have none."""
    classmate = make_user("Cal Same", cohort="Allagi")
    alumni = make_user("Al Um", role="alumni", cohort=" allagi ")
    data = make_user("Dee Data", cohort="Artemis")
    for number, (who, name) in enumerate(
            [(ben, "telos"), (data, "artemis"), (classmate, "same"),
             (alumni, "alumni"), (staff, "staff"), (ana, "mine")]):
        new_post(conn, who, now=number, title=name)
    found = posts.list_posts(conn, ana, other_cohorts=True)
    assert titles(found) == ["artemis", "telos"]


def test_posts_for_one_office(conn, ana, ben):
    for number in range(7):
        new_post(conn, ana, now=number * 100, title=f"p{number}")
    new_post(conn, ben, title="ben's")
    found = posts.list_posts(conn, ben, author_id=ana, limit=5)
    assert titles(found) == ["p6", "p5", "p4", "p3", "p2"]


def test_reply_and_reply_count(conn, ana, ben):
    post = new_post(conn, ana)
    posts.add_reply(conn, post, ben, " Me! ", now=2000)
    [reply] = posts.get_post(conn, post)["replies"]
    assert (reply["body"], reply["author_id"], reply["first_name"]) == (
        "Me!", ben, "Ben")
    assert posts.list_posts(conn, ana)[0]["reply_count"] == 1


@pytest.mark.parametrize("body, message", [
    ("  ", "Please write your reply"),
    ("r" * 1001, "1001 characters. The limit is 1000"),
])
def test_bad_reply_is_not_saved(conn, ana, body, message):
    post = new_post(conn, ana)
    with pytest.raises(ValueError, match=message):
        posts.add_reply(conn, post, ana, body)
    assert posts.get_post(conn, post)["replies"] == []


def test_same_reply_sent_twice_is_saved_once(conn, ana, ben):
    post = new_post(conn, ana)
    first = posts.add_reply(conn, post, ben, "Yes", now=2000)
    assert posts.add_reply(conn, post, ben, "Yes", now=2010) == first
    assert posts.add_reply(conn, post, ben, "Yes", now=2100) != first


@pytest.mark.parametrize("post_id", [999, 1])
def test_cannot_reply_to_a_missing_or_deleted_post(conn, ana, post_id):
    post = new_post(conn, ana)
    posts.delete_post(conn, post, ana)
    with pytest.raises(posts.Gone):
        posts.add_reply(conn, post_id, ana, "hello?")


def test_author_deletes_own_post_and_it_is_hidden_not_erased(conn, ana):
    post = new_post(conn, ana)
    assert posts.delete_post(conn, post, ana)
    assert posts.get_post(conn, post) is None
    assert posts.list_posts(conn, ana) == []
    assert conn.execute("SELECT deleted FROM posts").fetchone()[0] == 1
    assert posts.delete_post(conn, post, ana)  # again is harmless


def test_a_fellow_cannot_delete_someone_elses(conn, ana, ben):
    post = new_post(conn, ana)
    reply = posts.add_reply(conn, post, ana, "mine")
    assert not posts.delete_post(conn, post, ben)
    assert not posts.delete_reply(conn, reply, ben)
    assert not posts.delete_reply(conn, reply, 999)
    assert len(posts.get_post(conn, post)["replies"]) == 1


def test_staff_can_remove_anything(conn, ana, staff):
    post = new_post(conn, ana)
    reply = posts.add_reply(conn, post, ana, "rude")
    assert posts.delete_reply(conn, reply, staff)
    assert posts.get_post(conn, post)["replies"] == []
    assert posts.delete_post(conn, post, staff)
    assert posts.get_post(conn, post) is None


def test_database_refuses_bad_rows(conn, ana):
    """The tables protect themselves even if a rule were skipped."""
    for sql in (
            "INSERT INTO posts (author_id, type, title, body, topic, created_at)"
            f" VALUES ({ana}, 'Rant', 't', 'b', 'Coding', 1)",
            "INSERT INTO replies (post_id, author_id, body, created_at)"
            f" VALUES (999, {ana}, 'b', 1)"):
        with pytest.raises(sqlite3.IntegrityError):
            conn.execute(sql)


@pytest.mark.parametrize("topic", TOPICS)
def test_each_topic_is_saved(conn, ana, topic):
    assert posts.get_post(conn, new_post(conn, ana, topic=topic))["topic"] == topic


def test_two_clicks_at_once_post_once(conn, settings, ana):
    """The repeat check and the save happen as one step."""
    run_during_insert(settings, lambda c: new_post(c, ana),
                      lambda c: new_post(c, ana), table="posts")
    assert len(posts.list_posts(conn, ana)) == 1


def test_two_clicks_at_once_reply_once(conn, settings, ana):
    post = new_post(conn, ana)
    run_during_insert(settings, lambda c: posts.add_reply(c, post, ana, "Yes"),
                      lambda c: posts.add_reply(c, post, ana, "Yes"),
                      table="replies")
    assert len(posts.get_post(conn, post)["replies"]) == 1


# --- Removing replies on your own post ---

def removal_record(conn, table="replies"):
    return conn.execute(
        f"SELECT deleted, deleted_by, deleted_at FROM {table}").fetchone()


def test_post_owner_can_remove_a_reply_and_it_is_recorded(conn, ana, ben):
    post = new_post(conn, ana)
    reply = posts.add_reply(conn, post, ben, "Ben's")
    assert posts.delete_reply(conn, reply, ana, now=5000) == post
    assert posts.get_post(conn, post)["replies"] == []
    row = removal_record(conn)
    assert tuple(row) == (1, ana, 5000)
    assert conn.execute("SELECT body, author_id FROM replies").fetchone()[:] == ("Ben's", ben)


def test_owning_a_post_gives_no_power_on_other_posts(conn, ana, ben, make_user):
    cal = make_user("Cal Same", cohort="Allagi")
    new_post(conn, ana, title="Ana's")
    bens = new_post(conn, ben, title="Ben's")
    reply = posts.add_reply(conn, bens, cal, "on Ben's post")
    assert posts.delete_reply(conn, reply, ana) is None
    assert posts.get_removable_reply(conn, reply, ana) is None
    assert removal_record(conn)["deleted"] == 0


def test_removing_again_keeps_the_first_record(conn, ana, ben, staff):
    post = new_post(conn, ana)
    reply = posts.add_reply(conn, post, ben, "x")
    posts.delete_reply(conn, reply, ana, now=10)
    posts.delete_reply(conn, reply, staff, now=20)
    posts.delete_post(conn, post, staff, now=30)
    posts.delete_post(conn, post, ana, now=40)
    assert tuple(removal_record(conn)) == (1, ana, 10)
    assert tuple(removal_record(conn, "posts")) == (1, staff, 30)


# --- Editing ---

def edit(conn, post, who, now=2000.0, **changes):
    values = dict(title="Lunch", body="Who is in?",
                  topic="Life and interests", link="")
    return posts.update_post(conn, post, who, now=now, **{**values, **changes})


def test_author_edits_and_keeps_date_type_and_replies(conn, ana, ben):
    post = new_post(conn, ana, now=1000)
    posts.add_reply(conn, post, ben, "Me")
    assert edit(conn, post, ana, title=" Dinner ", topic="Other",
                link="https://example.com/x")
    found = posts.get_post(conn, post)
    assert (found["title"], found["topic"], found["link"], found["type"],
            found["created_at"], found["edited_at"]) == (
        "Dinner", "Other", "https://example.com/x", "Social", 1000, 2000)
    assert [r["body"] for r in found["replies"]] == ["Me"]


def test_saving_without_changes_is_not_an_edit(conn, ana):
    post = new_post(conn, ana)
    assert edit(conn, post, ana)
    assert posts.get_post(conn, post)["edited_at"] is None


@pytest.mark.parametrize("who", ["ben", "staff"])
def test_nobody_else_can_edit_not_even_staff(conn, ana, request, who):
    post = new_post(conn, ana)
    assert not edit(conn, post, request.getfixturevalue(who), title="Taken")
    assert posts.get_post(conn, post)["title"] == "Lunch"


@pytest.mark.parametrize("changes, message", [
    ({"title": " "}, "Please enter a title"),
    ({"body": "b" * 2001}, "The limit is 2000"),
    ({"topic": "Gossip"}, "Choose a topic"),
    ({"link": "javascript:alert(1)"}, "Start the link with https://"),
])
def test_bad_edit_changes_nothing(conn, ana, changes, message):
    post = new_post(conn, ana)
    with pytest.raises(ValueError, match=message):
        edit(conn, post, ana, **changes)
    found = posts.get_post(conn, post)
    assert (found["title"], found["edited_at"]) == ("Lunch", None)


def test_a_solved_or_closed_request_cannot_be_edited(conn, ana):
    post = new_post(conn, ana, type="Ask for help")
    with conn:  # milestone 4 builds the button that sets this
        conn.execute("UPDATE posts SET closed_at = 1500")
    with pytest.raises(posts.Closed):
        edit(conn, post, ana, title="Changed")
    assert posts.get_post(conn, post)["title"] == "Lunch"


def test_a_deleted_post_cannot_be_edited(conn, ana):
    post = new_post(conn, ana)
    posts.delete_post(conn, post, ana)
    with pytest.raises(posts.Gone):
        edit(conn, post, ana, title="Back")


def test_something_removed_before_records_began_stays_unknown(conn, ana, staff):
    post = new_post(conn, ana)
    with conn:
        conn.execute("UPDATE posts SET deleted = 1")
    assert posts.delete_post(conn, post, staff, now=99)
    assert tuple(removal_record(conn, "posts")) == (1, None, None)


def test_a_reply_on_a_deleted_post_cannot_be_removed(conn, ana, ben):
    post = new_post(conn, ana)
    reply = posts.add_reply(conn, post, ben, "x")
    posts.delete_post(conn, post, ana)
    assert posts.delete_reply(conn, reply, ben) is None
    assert tuple(removal_record(conn)) == (0, None, None)
