"""Clearer contacts and skill actions, readable links, and no page caching."""

import pytest

from src import offices
from tests.test_offices import add, log_in


@pytest.fixture
def ana(make_user):
    return make_user("Ana Reyes")


def test_additional_methods_are_explained_and_counted(client, conn, ana):
    log_in(client)
    text = client.get("/office/edit/contacts").text
    assert "<h3>Additional contact methods</h3>" in text
    assert "0 of 6 used" in text
    assert "Method 1 name" in text and "Method 1 username or link" in text
    assert "clear both of its boxes" in text
    offices.set_contacts(conn, ana, {}, [("Discord", "ana")])
    assert "1 of 6 used" in client.get("/office/edit/contacts").text


def test_clearing_both_boxes_removes_a_method(client, conn, ana):
    """What the instructions say to do works."""
    offices.set_contacts(conn, ana, {}, [("Discord", "a"), ("Twitch", "b")])
    log_in(client)
    client.post("/office/contacts", data={
        "custom_name_1": "", "custom_value_1": "",
        "custom_name_2": "Twitch", "custom_value_2": "b"})
    saved = offices.get_office(conn, ana)["contacts"]
    assert [c["label"] for c in saved] == ["Twitch"]


@pytest.mark.parametrize("values, custom, words, site", [
    ({"github": "https://github.com/ana"}, [], "GitHub profile", "github.com"),
    ({"linkedin": "https://www.linkedin.com/in/ana"}, [], "LinkedIn profile",
     "www.linkedin.com"),
    ({"slack": "https://team.slack.com/team/U1"}, [], "Slack profile",
     "team.slack.com"),
    ({"slack": "https://team.slack.com/archives/C1"}, [], "Slack link",
     "team.slack.com"),
    ({}, [("Portfolio", "https://ana.example.com/a?b=1&c=2")],
     "Open Portfolio", "ana.example.com"),
])
def test_links_have_readable_text_and_name_the_site(
        client, conn, ana, values, custom, words, site):
    offices.set_contacts(conn, ana, values, custom)
    log_in(client)
    text = client.get(f"/office/{ana}").text
    url = (list(values.values()) or [custom[0][1]])[0]
    address = url.replace("&", "&amp;")
    link = text.split(f'href="{address}"')[1].split("</a>")[0]
    assert words in link and f"({site})" in link  # both read aloud
    assert address not in link  # the long address is not the text


def test_lookalike_domains_are_shown_encoded(client, conn, ana):
    """A Cyrillic "a" can't pass for a Latin one."""
    offices.set_contacts(conn, ana, {}, [("Site", "https://ex\u0430mple.com/x")])
    log_in(client)
    text = client.get(f"/office/{ana}").text
    assert "(xn--exmple-4nf.com)" in text
    assert 'href="https://ex\u0430mple.com/x"' in text  # destination unchanged


def test_skill_link_is_readable(client, conn, ana):
    add(conn, ana, "Maps", link="https://example.com/" + "a" * 100)
    log_in(client)
    text = client.get(f"/office/{ana}").text
    link = text.split(f'href="https://example.com/{"a" * 100}"')[1].split("</a>")[0]
    assert "Visit link" in link and "(example.com)" in link and "Maps" in link


def test_delete_looks_different_and_still_asks_first(client, conn, ana):
    add(conn, ana)
    log_in(client)
    text = client.get("/office/edit/skills").text
    assert 'class="edit" href="/office/items/1/edit"' in text
    assert 'class="delete" href="/office/items/1/delete"' in text
    client.get("/office/items/1/delete")
    assert len(offices.get_office(conn, ana)["items"]) == 1


@pytest.mark.parametrize("path", [
    "/login", "/signup", "/", "/people", "/office/1", "/office/edit",
    "/office/999"])
def test_pages_are_not_kept_by_the_browser(client, ana, path):
    """After logout on a shared computer, Back can't show a saved copy."""
    log_in(client)
    assert client.get(path).headers["cache-control"] == "no-store"


def test_redirects_are_not_kept_but_the_stylesheet_may_be(client):
    assert client.get("/").headers["cache-control"] == "no-store"
    assert "cache-control" not in client.get("/static/style.css").headers


def test_slackline_is_not_mistaken_for_slack(client, conn, ana):
    offices.set_contacts(conn, ana, {}, [("Slackline club", "https://example.com")])
    with pytest.raises(ValueError, match="must be on slack.com"):
        offices.set_contacts(conn, ana, {}, [("Work Slack", "https://example.com")])


def test_out_of_date_message_does_not_promise_the_text_is_there(client):
    client.get("/login")
    text = client.request("POST", "/logout").text
    assert "still there, then open the page again" in text


@pytest.mark.parametrize("path", [
    "/office/edit", "/office/edit/skills", "/office/edit/contacts"])
def test_the_open_tab_is_marked(client, ana, path):
    log_in(client)
    text = client.get(path).text
    assert f'href="{path}" aria-current="page"' in text
    assert text.count('aria-current="page"') == 1


def test_shared_email_opens_a_new_message(client, conn, ana):
    offices.set_contacts(conn, ana, {"email": "hello@example.com"})
    log_in(client)
    assert 'href="mailto:hello@example.com"' in client.get(f"/office/{ana}").text


def test_outside_links_open_in_a_new_tab(client, conn, ana):
    """Agora stays open, and the new page can't reach back into it."""
    offices.set_contacts(conn, ana, {
        "github": "https://github.com/ana", "email": "hello@example.com"})
    add(conn, ana, link="https://example.com/maps")
    log_in(client)
    text = client.get(f"/office/{ana}").text
    for url in ("https://github.com/ana", "https://example.com/maps"):
        tag, rest = text.split(f'href="{url}"')[1].split(">", 1)
        assert 'target="_blank"' in tag and 'rel="noopener noreferrer"' in tag
        assert "opens in a new tab" in rest.split("</a>")[0]
    assert text.count('target="_blank"') == 2  # not email or Agora's own links


NOTICE = ("Marcy Agora is a personal fellowship project. It is not an official "
          "Marcy Lab School product.")


@pytest.mark.parametrize("url", ["/login", "/signup", "/no-such-page"])
def test_every_page_says_it_is_a_personal_project(client, url):
    assert NOTICE in client.get(url).text


def test_the_notice_is_there_after_logging_in_too(client, make_user):
    make_user("Ana Example")
    client.post("/login", data={"email": "ana.example@example.com",
                                "password": "Sunflower-42!"})
    for url in ("/", "/board", "/people"):
        page = client.get(url)
        assert page.status_code == 200 and NOTICE in page.text
