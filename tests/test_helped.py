"""Solved requests, the archive and the helped count."""

import pytest
from fastapi.testclient import TestClient

from src import posts
from tests.test_offices import log_in, run_during_insert
from tests.test_posts import new_post


@pytest.fixture
def ana(make_user):
    return make_user("Ana Reyes", cohort="Allagi")


@pytest.fixture
def dee(make_user):
    return make_user("Dee Data", cohort="Artemis")


@pytest.fixture
def cal(make_user):
    return make_user("Cal Same", cohort="Allagi")


@pytest.fixture
def staff(make_user):
    return make_user("Sam Staff", role="staff", cohort="")


def request_with_reply(conn, asker, helper, **changes):
    """A help request that `helper` has replied to: (post id, reply id)."""
    post = new_post(conn, asker, type="Ask for help", **changes)
    return post, posts.add_reply(conn, post, helper, "I can help")


def solve(conn, asker, helper, **changes):
    post, reply = request_with_reply(conn, asker, helper, **changes)
    posts.mark_solved(conn, post, asker, helper)
    return post, reply


def state(conn, post):
    row = conn.execute("SELECT closed_at, helper_id FROM posts WHERE id = ?",
                       (post,)).fetchone()
    return row["closed_at"] is not None, row["helper_id"]


def test_solving_raises_the_count(conn, ana, dee):
    post, _ = solve(conn, dee, ana)
    assert state(conn, post) == (True, ana)
    assert posts.helped_count(conn, ana) == {"total": 1, "other_cohorts": 1}


def test_the_same_person_counts_once(conn, ana, dee):
    solve(conn, dee, ana, title="one")
    solve(conn, dee, ana, title="two")
    assert posts.helped_count(conn, ana) == {"total": 1, "other_cohorts": 1}


@pytest.mark.parametrize("asker", ["cal", "staff"])
def test_own_cohort_and_staff_are_not_other_cohorts(conn, ana, request, asker):
    solve(conn, request.getfixturevalue(asker), ana)
    assert posts.helped_count(conn, ana) == {"total": 1, "other_cohorts": 0}


def test_cannot_choose_yourself(conn, ana):
    post, _ = request_with_reply(conn, ana, ana)
    with pytest.raises(ValueError, match="yourself"):
        posts.mark_solved(conn, post, ana, ana)
    assert state(conn, post) == (False, None)


@pytest.mark.parametrize("removed_first", [False, True])
def test_helper_must_have_a_visible_reply(conn, ana, dee, removed_first):
    post = new_post(conn, ana, type="Ask for help")
    if removed_first:
        posts.delete_reply(conn, posts.add_reply(conn, post, dee, "hm"), ana)
    with pytest.raises(ValueError, match="replied"):
        posts.mark_solved(conn, post, ana, dee)
    assert state(conn, post) == (False, None)


@pytest.mark.parametrize("who", ["dee", "staff"])
def test_only_the_asker_can_solve_or_close(conn, ana, dee, request, who):
    post, _ = request_with_reply(conn, ana, dee)
    other = request.getfixturevalue(who)
    with pytest.raises(ValueError):
        posts.mark_solved(conn, post, other, dee)
    with pytest.raises(ValueError):
        posts.close_request(conn, post, other)
    assert state(conn, post) == (False, None)


def test_only_help_requests_can_be_solved_or_closed(conn, ana, dee):
    post = new_post(conn, ana, type="Social")
    posts.add_reply(conn, post, dee, "hi")
    with pytest.raises(ValueError, match="help request"):
        posts.mark_solved(conn, post, ana, dee)
    with pytest.raises(ValueError, match="help request"):
        posts.close_request(conn, post, ana)


def test_solving_is_final(conn, ana, dee, cal):
    post, _ = solve(conn, ana, dee)
    with pytest.raises(posts.Closed):
        posts.mark_solved(conn, post, ana, cal)
    with pytest.raises(posts.Closed):
        posts.close_request(conn, post, ana)
    assert state(conn, post) == (True, dee)


def test_closing_gives_no_credit(conn, ana, dee):
    post, _ = request_with_reply(conn, ana, dee)
    posts.close_request(conn, post, ana)
    assert state(conn, post) == (True, None)
    assert posts.helped_count(conn, dee) == {"total": 0, "other_cohorts": 0}


@pytest.mark.parametrize("finish", ["solve", "close"])
def test_a_closed_request_takes_no_new_replies(conn, ana, dee, finish):
    post, _ = request_with_reply(conn, ana, dee)
    if finish == "solve":
        posts.mark_solved(conn, post, ana, dee)
    else:
        posts.close_request(conn, post, ana)
    with pytest.raises(posts.Closed):
        posts.add_reply(conn, post, dee, "one more thing")
    assert len(posts.get_post(conn, post)["replies"]) == 1


def test_closed_requests_move_to_the_archive(conn, ana, dee):
    solve(conn, ana, dee, title="Git rebase", body="It CONFLICTS every time")
    new_post(conn, ana, title="Still open", type="Ask for help")

    def found(**filters):
        return [p["title"] for p in posts.list_posts(conn, ana, **filters)]

    assert found() == ["Still open"]
    assert found(archived=True) == ["Git rebase"]
    assert found(archived=True, search="conflicts rebase") == ["Git rebase"]
    assert found(archived=True, search="docker") == []
    assert sorted(found(archived=None)) == ["Git rebase", "Still open"]


@pytest.mark.parametrize("what", ["post", "reply"])
def test_removing_the_request_or_reply_keeps_the_credit(conn, ana, dee, what):
    post, reply = solve(conn, ana, dee)
    if what == "post":
        assert posts.delete_post(conn, post, ana)
    else:
        assert posts.delete_reply(conn, reply, ana)
    assert posts.helped_count(conn, dee) == {"total": 1, "other_cohorts": 1}


def test_solving_twice_at_once_keeps_one_helper(conn, settings, ana, dee, cal):
    post, _ = request_with_reply(conn, ana, dee)
    posts.add_reply(conn, post, cal, "me too")
    second = []

    def other(c):
        try:
            posts.mark_solved(c, post, ana, cal)
        except posts.Closed:
            second.append("closed")

    run_during_insert(settings, lambda c: posts.mark_solved(c, post, ana, dee),
                      other, start="UPDATE posts SET closed_at")
    assert state(conn, post) == (True, dee) and second == ["closed"]


# --- Through the pages ---

def test_solving_through_the_page(client, conn, ana, dee):
    request_with_reply(conn, ana, dee)
    log_in(client)
    page = client.get("/posts/1").text
    assert 'action="/posts/1/solve"' in page and "Dee Data · Artemis" in page
    done = client.post("/posts/1/solve", data={"helper_id": str(dee)})
    assert done.headers["location"] == "/posts/1?saved=solved"
    after = client.get(done.headers["location"]).text
    assert "Solved with help from" in after and "Your reply" not in after
    assert 'action="/posts/1/solve"' not in after and "/posts/1/edit" not in after
    assert "Helped 1 person, 1 from other cohorts" in client.get(f"/office/{dee}").text
    again = client.post("/posts/1/solve", data={"helper_id": str(dee)})
    assert again.headers["location"] == "/posts/1?saved=closed"


@pytest.mark.parametrize("helper", ["", "abc", "999", "99999999999999999999"])
def test_a_bad_helper_choice_changes_nothing(client, conn, ana, dee, helper):
    post, _ = request_with_reply(conn, ana, dee)
    log_in(client)
    response = client.post("/posts/1/solve", data={"helper_id": helper})
    assert response.status_code == 400 and "replied" in response.text
    assert state(conn, post) == (False, None)


def test_closing_asks_first(client, conn, ana, dee):
    post, _ = request_with_reply(conn, ana, dee)
    log_in(client)
    assert 'href="/posts/1/close"' in client.get("/posts/1").text
    assert "can't be undone" in client.get("/posts/1/close").text
    assert state(conn, post) == (False, None)
    done = client.post("/posts/1/close")
    assert done.headers["location"] == "/posts/1?saved=closed"
    assert state(conn, post) == (True, None)
    assert "Closed without a helper" in client.get("/posts/1").text


def test_others_get_no_solve_or_close(client, conn, ana, dee):
    post, _ = request_with_reply(conn, ana, dee)
    log_in(client, "dee.data@example.com")
    page = client.get("/posts/1").text
    assert "/solve" not in page and "/close" not in page
    for response in (client.post("/posts/1/solve", data={"helper_id": str(dee)}),
                     client.get("/posts/1/close"), client.post("/posts/1/close")):
        assert response.status_code == 404
    assert state(conn, post) == (False, None)


@pytest.mark.parametrize("path", ["/posts/1/solve", "/posts/1/close"])
def test_solving_needs_the_token(client, conn, ana, dee, path):
    post, _ = request_with_reply(conn, ana, dee)
    log_in(client)
    forged = TestClient.post(client, path, data={"helper_id": str(dee)})
    assert forged.status_code == 403 and state(conn, post) == (False, None)


@pytest.mark.parametrize("path", ["/archive", "/posts/1/close"])
def test_archive_needs_login(client, path):
    assert client.get(path).headers["location"] == "/login"


def test_reply_that_arrives_after_closing_keeps_the_text(client, conn, ana, dee):
    post, _ = request_with_reply(conn, ana, dee)
    posts.close_request(conn, post, ana)
    log_in(client, "dee.data@example.com")
    response = client.post("/posts/1/replies", data={"body": "My long answer"})
    assert response.status_code == 409
    assert "was closed" in response.text and "My long answer" in response.text


def test_archive_page_and_search(client, conn, ana, dee):
    solve(conn, ana, dee, title="Git <b>rebase</b>")
    log_in(client)
    assert 'href="/archive"' in client.get("/board").text
    assert "rebase" not in client.get("/board").text
    archive = client.get("/archive").text
    assert "Git &lt;b&gt;rebase" in archive and "Solved" in archive
    assert "rebase" in client.get("/archive?q=REBASE").text
    empty = client.get("/archive?q=<i>docker").text
    assert "No closed requests match" in empty and "<i>docker" not in empty
    assert "Solved" in client.get(f"/office/{ana}").text  # still a recent post


def test_a_new_person_shows_no_count(client, conn, ana):
    log_in(client)
    assert "Helped" not in client.get(f"/office/{ana}").text


def test_several_different_people_are_each_counted(client, conn, ana, dee, cal,
                                                   staff, make_user):
    ari = make_user("Ari Data", cohort="Artemis")
    for asker in (dee, ari, cal, staff):
        solve(conn, asker, ana, title=f"from {asker}")
    assert posts.helped_count(conn, ana) == {"total": 4, "other_cohorts": 2}
    log_in(client)
    assert "Helped 4 people, 2 from other cohorts" in client.get(
        f"/office/{ana}").text


def test_anyone_logged_in_can_read_the_archive(client, conn, ana, dee):
    solve(conn, ana, dee, title="Git rebase")
    log_in(client, "dee.data@example.com")
    assert "Git rebase" in client.get("/archive").text
    assert client.get("/posts/1").status_code == 200


def test_the_archive_is_last_closed_first_and_hides_deleted(conn, ana, dee):
    first, _ = request_with_reply(conn, ana, dee, title="made first", now=1)
    second, _ = request_with_reply(conn, ana, dee, title="made second", now=2)
    posts.close_request(conn, second, ana, now=10)
    posts.close_request(conn, first, ana, now=20)

    def found(**filters):
        return [p["title"] for p in posts.list_posts(conn, ana, archived=True,
                                                     **filters)]

    assert found() == ["made first", "made second"]
    assert found(search="made docker") == []  # every word must match
    posts.delete_post(conn, first, ana)
    assert found() == ["made second"]


def test_search_matches_accents_however_they_were_typed(client, conn, ana, dee):
    solve(conn, ana, dee, title="Résumé review")
    log_in(client)
    # The same word with each accent sent as a separate character.
    page = client.get("/archive", params={"q": "Re\u0301sume\u0301"}).text
    assert "review</a>" in page


def test_the_asker_is_told_to_reply_before_finishing(client, conn, ana, dee):
    request_with_reply(conn, ana, dee)
    log_in(client)
    assert "Send any last reply first" in client.get("/posts/1").text


def test_staff_offices_leave_out_other_cohorts(client, conn, ana, staff):
    solve(conn, ana, staff)
    log_in(client)
    page = client.get(f"/office/{staff}").text
    assert "Helped 1 person</strong>" in page and "other cohorts" not in page
