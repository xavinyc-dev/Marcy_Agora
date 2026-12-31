"""The Post Board pages, used the way a browser uses them."""

from datetime import datetime, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src import posts, web
from tests.test_offices import log_in
from tests.test_posts import new_post

POST = dict(type="Ask for help", title="Stuck on joins", body="Any tips?",
            topic="Coding", link="")


@pytest.fixture
def ana(make_user):
    return make_user("Ana Reyes", cohort="Allagi")


@pytest.fixture
def ben(make_user):
    return make_user("Ben Okafor", cohort="Telos")


def as_ben(client):
    log_in(client, "ben.okafor@example.com")


@pytest.mark.parametrize("path", [
    "/board", "/board/new", "/posts/1", "/posts/1/delete", "/replies/1/delete"])
def test_board_needs_login(client, path):
    response = client.get(path)
    assert (response.status_code, response.headers["location"]) == (303, "/login")


@pytest.mark.parametrize("path", [
    "/board", "/posts/1/replies", "/posts/1/delete", "/replies/1/delete"])
def test_every_board_form_needs_the_token(client, conn, ana, path):
    post = new_post(conn, ana)
    posts.add_reply(conn, post, ana, "first")
    log_in(client)
    response = TestClient.post(client, path, data={**POST, "body": "forged"})
    assert response.status_code == 403
    assert len(posts.list_posts(conn, ana)) == 1
    assert len(posts.get_post(conn, post)["replies"]) == 1


def test_post_reply_and_delete_journey(client, conn, ana, ben):
    log_in(client)
    made = client.post("/board", data=POST)
    assert (made.status_code, made.headers["location"]) == (303, "/posts/1")

    as_ben(client)
    board = client.get("/board").text
    for expected in ("Stuck on joins", "Ana Reyes", "SWE Fellow", "Allagi",
                     "Ask for help", "Coding", f'href="/office/{ana}"',
                     "0 replies"):
        assert expected in board
    replied = client.post("/posts/1/replies", data={"body": "Draw the tables"})
    assert replied.headers["location"] == "/posts/1#reply-1"
    page = client.get("/posts/1").text
    assert "Draw the tables" in page and 'href="/posts/1/delete"' not in page
    assert 'href="/replies/1/delete"' in page
    assert "1 reply" in client.get("/board").text

    assert client.get("/replies/1/delete").status_code == 200
    assert len(posts.get_post(conn, 1)["replies"]) == 1  # asking is not deleting
    gone = client.post("/replies/1/delete")
    assert gone.headers["location"] == "/posts/1?saved=reply_removed"
    assert "Draw the tables" not in client.get("/posts/1").text

    log_in(client)
    assert 'href="/posts/1/delete"' in client.get("/posts/1").text
    assert client.post("/posts/1/delete").headers["location"] == "/board?saved=deleted"
    assert client.get("/posts/1").status_code == 404
    assert "No posts yet" in client.get("/board").text


def test_cannot_delete_someone_elses_through_the_page(client, conn, ana, ben):
    post = new_post(conn, ana)
    posts.add_reply(conn, post, ana, "mine")
    as_ben(client)
    for response in (
            client.get("/posts/1/delete"), client.get("/replies/1/delete"),
            client.post("/posts/1/delete", data={"user_id": str(ana)}),
            client.post("/replies/1/delete", data={"user_id": str(ana)})):
        assert response.status_code == 404
    assert len(posts.get_post(conn, post)["replies"]) == 1


def test_a_forged_author_is_ignored(client, conn, ana, ben):
    as_ben(client)
    client.post("/board", data={**POST, "author_id": str(ana)})
    client.post("/posts/1/replies", data={"body": "hi", "author_id": str(ana)})
    post = posts.get_post(conn, 1)
    assert (post["author_id"], post["replies"][0]["author_id"]) == (ben, ben)


def test_staff_see_delete_and_no_cohort_filter(client, conn, ana, make_user):
    make_user("Sam Staff", role="staff", cohort="")
    post = new_post(conn, ana)
    posts.add_reply(conn, post, ana, "x")
    log_in(client, "sam.staff@example.com")
    page = client.get("/posts/1").text
    assert 'href="/posts/1/delete"' in page and 'href="/replies/1/delete"' in page
    assert "other cohorts" not in client.get("/board").text
    assert client.post("/posts/1/delete").status_code == 303


def test_filters_through_the_page(client, conn, ana, ben):
    new_post(conn, ana, title="allagi-coding", topic="Coding")
    new_post(conn, ben, title="telos-data", topic="Data", type="Share work")
    log_in(client)
    text = client.get("/board?other=1").text
    assert "telos-data" in text and "allagi-coding" not in text
    text = client.get("/board?topic=Coding").text
    assert "allagi-coding" in text and "telos-data" not in text
    assert 'value="Coding" selected' in text
    assert "No posts match" in client.get("/board?type=Social&topic=Data").text
    assert "telos-data" in client.get("/board?type=nonsense").text


@pytest.mark.parametrize("changes, message", [
    ({"title": ""}, "Please enter a title"),
    ({"body": "B" * 2001}, "The limit is 2000"),
    ({"link": "example.com"}, "Start the link with https://"),
])
def test_refused_post_keeps_what_was_typed(client, conn, ana, changes, message):
    log_in(client)
    data = {**POST, "title": "My <b>title</b>", **changes}
    response = client.post("/board", data=data)
    assert response.status_code == 400
    assert message in response.text and "<title>Error:" in response.text
    assert 'aria-invalid="true"' in response.text
    for typed in (data["body"], data["link"]):
        assert typed in response.text
    if data["title"]:
        assert "My &lt;b&gt;title&lt;/b&gt;" in response.text
    assert 'value="Coding" selected' in response.text
    assert posts.list_posts(conn, ana) == []


def test_refused_reply_keeps_what_was_typed(client, conn, ana):
    new_post(conn, ana)
    log_in(client)
    response = client.post("/posts/1/replies", data={"body": "R" * 1001})
    assert response.status_code == 400
    assert "R" * 1001 in response.text and "The limit is 1000" in response.text


def test_reply_to_a_just_deleted_post_keeps_the_text(client, conn, ana):
    post = new_post(conn, ana)
    posts.delete_post(conn, post, ana)
    log_in(client)
    response = client.post("/posts/1/replies", data={"body": "My long answer"})
    assert response.status_code == 404
    assert "was deleted" in response.text and "My long answer" in response.text


def test_html_is_escaped_and_links_are_safe(client, conn, ana):
    new_post(conn, ana, title="<script>x</script>", body="<img src=x>",
             link="https://example.com/a")
    log_in(client)
    for path in ("/board", "/posts/1"):
        text = client.get(path).text
        assert "<script>x" not in text and "<img src=x>" not in text
    text = client.get("/posts/1").text
    link = text.split('href="https://example.com/a"')[1]
    assert 'target="_blank"' in link and 'rel="noopener noreferrer"' in link
    assert "(example.com)" in link.split("</a>")[0]


def test_office_shows_recent_posts(client, conn, ana, ben):
    new_post(conn, ana, title="Ana wrote this")
    new_post(conn, ben, title="Ben wrote this")
    log_in(client)
    text = client.get(f"/office/{ana}").text
    assert "Recent posts" in text and "Ana wrote this" in text
    assert "Ben wrote this" not in text


@pytest.mark.parametrize("path", [
    "/posts/999", "/posts/abc", "/posts/0", "/posts/99999999999999999999",
    "/replies/999/delete"])
def test_missing_posts_show_a_friendly_page(client, ana, path):
    log_in(client)
    response = client.get(path)
    assert response.status_code == 404 and "Page not found" in response.text


def test_board_is_linked_from_every_page(client, ana):
    log_in(client)
    for path in ("/", "/people", "/office/1"):
        assert 'href="/board"' in client.get(path).text


def test_error_summary_is_at_the_top_of_a_long_thread(client, conn, ana):
    new_post(conn, ana)
    log_in(client)
    text = client.post("/posts/1/replies", data={"body": ""}).text
    assert text.index('role="alert"') < text.index("<h1>")


def test_pressing_delete_twice_still_says_deleted(client, conn, ana, ben):
    post = new_post(conn, ana)
    posts.add_reply(conn, post, ana, "x")
    log_in(client)
    for path, address in (
            ("/replies/1/delete", "/posts/1?saved=reply_removed"),
            ("/posts/1/delete", "/board?saved=deleted")):
        assert client.post(path).headers["location"] == address
        assert client.post(path).headers["location"] == address
    as_ben(client)  # someone else still learns nothing
    for path in ("/replies/1/delete", "/posts/1/delete"):
        assert client.post(path).status_code == 404


def test_type_and_topic_are_not_chosen_for_you(client, conn, ana):
    log_in(client)
    assert client.get("/board/new").text.count(
        '<option value="">Choose one</option>') == 2


def test_windows_is_given_a_time_zone_list():
    """Windows has none built in, so the install must bring one."""
    lines = (Path(__file__).parent.parent / "requirements.txt").read_text(
        encoding="utf-8").splitlines()
    assert any(line.startswith("tzdata==") and 'sys_platform == "win32"' in line
               for line in lines)


def test_summer_dates_use_new_york_daylight_time():
    # 04:30 UTC on July 1 is 00:30 in New York, not still June 30.
    when = datetime(2027, 7, 1, 4, 30, tzinfo=timezone.utc)
    assert web.day(when.timestamp()) == "Jul 1, 2027"


def test_filters_start_closed_and_say_what_is_on(client, conn, ana, ben):
    new_post(conn, ben, title="telos-data", topic="Data", type="Share work")
    log_in(client)
    plain = client.get("/board").text
    assert '<details class="filters">' in plain and "Filter posts</summary>" in plain
    assert "Showing:" not in plain and "Clear filters" not in plain
    text = client.get("/board?type=Share+work&topic=Data&other=1").text
    assert "Showing: Share work · Data · From other cohorts" in text
    assert '<a href="/board">Clear filters</a>' in text
    assert '<details class="filters">' in text  # stays closed, posts come first


def test_each_post_has_a_short_preview_and_a_way_to_its_replies(client, conn, ana):
    new_post(conn, ana, body="Start of it. " + "word " * 100 + "THE-END")
    log_in(client)
    board = client.get("/board").text
    assert "Start of it." in board and "THE-END" not in board
    assert '<a href="/posts/1#replies">0 replies<span class="hidden-text"> to Lunch</span></a>' in board
    assert 'id="replies"' in client.get("/posts/1").text


def test_post_owner_removes_a_reply_after_confirming(client, conn, ana, ben):
    post = new_post(conn, ana)
    posts.add_reply(conn, post, ben, "Rude words")
    log_in(client)
    text = client.get("/posts/1").text
    assert 'href="/replies/1/delete">Remove reply' in text
    confirm = client.get("/replies/1/delete").text
    assert "Remove this reply?" in confirm and "Rude words" in confirm
    assert len(posts.get_post(conn, post)["replies"]) == 1
    done = client.post("/replies/1/delete")
    assert done.headers["location"] == "/posts/1?saved=reply_removed"
    again = client.post("/replies/1/delete")  # a double click says the same
    assert again.headers["location"] == done.headers["location"]
    after = client.get(done.headers["location"]).text
    assert "Reply removed." in after and "Rude words" not in after


def test_a_bystander_gets_no_remove_link(client, conn, ana, ben, make_user):
    cal = make_user("Cal Same", cohort="Allagi")
    post = new_post(conn, ana)
    posts.add_reply(conn, post, cal, "hi")
    as_ben(client)
    assert "/replies/1/delete" not in client.get("/posts/1").text
    assert client.post("/replies/1/delete").status_code == 404


EDIT = dict(title="Stuck on outer joins", body="Now with detail.",
            topic="Data", link="")


def test_editing_through_the_page(client, conn, ana, ben):
    new_post(conn, ana)
    log_in(client)
    assert 'href="/posts/1/edit"' in client.get("/posts/1").text
    form = client.get("/posts/1/edit").text
    assert 'value="Lunch"' in form and "Who is in?" in form
    assert 'name="type"' not in form and "Social" in form
    done = client.post("/posts/1/edit", data={**EDIT, "type": "Ask for help"})
    assert done.headers["location"] == "/posts/1?saved=edited"
    after = client.get(done.headers["location"]).text
    assert "Stuck on outer joins" in after and "Edited " in after
    assert posts.get_post(conn, 1)["type"] == "Social"
    assert "Edited " in client.get("/board").text


def test_a_new_post_does_not_say_edited(client, conn, ana):
    new_post(conn, ana)
    log_in(client)
    assert "Edited " not in client.get("/posts/1").text


def test_refused_edit_keeps_what_was_typed(client, conn, ana):
    new_post(conn, ana)
    log_in(client)
    response = client.post("/posts/1/edit", data={**EDIT, "title": ""})
    assert response.status_code == 400
    assert "Please enter a title" in response.text and "Now with detail." in response.text


def test_only_the_author_reaches_the_edit_page(client, conn, ana, ben):
    new_post(conn, ana)
    as_ben(client)
    assert "/posts/1/edit" not in client.get("/posts/1").text
    assert client.get("/posts/1/edit").status_code == 404
    assert client.post("/posts/1/edit", data=EDIT).status_code == 404
    assert posts.get_post(conn, 1)["title"] == "Lunch"


def test_edit_needs_login_and_the_token(client, conn, ana):
    new_post(conn, ana)
    assert client.get("/posts/1/edit").headers["location"] == "/login"
    log_in(client)
    assert TestClient.post(client, "/posts/1/edit", data=EDIT).status_code == 403
    assert posts.get_post(conn, 1)["title"] == "Lunch"


@pytest.mark.parametrize("change, status, message", [
    ("closed_at = 1500", 409, "can no longer be edited"),
    ("deleted = 1", 404, "was deleted"),
])
def test_edit_that_arrives_too_late_keeps_the_text(client, conn, ana, change,
                                                  status, message):
    new_post(conn, ana)
    with conn:
        conn.execute(f"UPDATE posts SET {change}")
    log_in(client)
    response = client.post("/posts/1/edit", data=EDIT)
    assert response.status_code == status
    assert message in response.text and "Now with detail." in response.text
    assert conn.execute("SELECT title FROM posts").fetchone()[0] == "Lunch"


def test_a_closed_request_offers_no_way_to_edit(client, conn, ana):
    new_post(conn, ana, type="Ask for help")
    with conn:
        conn.execute("UPDATE posts SET closed_at = 1500")
    log_in(client)
    assert "/posts/1/edit" not in client.get("/posts/1").text
    assert client.get("/posts/1/edit").status_code == 404
