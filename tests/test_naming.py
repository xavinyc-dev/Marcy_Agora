"""The same place is called the same thing everywhere."""

import re

import pytest

from tests.test_offices import log_in

NAV = [("/", "Campus"), ("/office/1", "My Office"),
       ("/people", "Community Directory"), ("/board", "Post Board")]


@pytest.fixture
def someone(client, make_user):
    make_user("Ana Reyes", cohort="Allagi")
    log_in(client)


@pytest.mark.parametrize("path", [
    "/", "/office/1", "/office/edit", "/people", "/board", "/board/new"])
def test_header_names(client, someone, path):
    nav = client.get(path).text.split('<nav aria-label="Main">')[1]
    links = re.findall(r'<a href="([^"]*)">([^<]*)</a>', nav.split("</nav>")[0])
    assert links == NAV


@pytest.mark.parametrize("path, heading", [
    ("/", "Campus"), ("/office/edit", "Edit My Office"),
    ("/people", "Community Directory"), ("/board", "Post Board")])
def test_page_headings_match(client, someone, path, heading):
    text = client.get(path).text
    assert f"<h1>{heading}</h1>" in text
    if path != "/office/edit":  # its tab is titled by the open section
        assert f"<title>{heading} · Marcy Agora</title>" in text


def test_no_old_names_are_left(client, someone):
    pages = "".join(client.get(path).text for path in (
        "/", "/office/1", "/office/edit", "/people", "/board", "/board/new"))
    for old in ("My office", ">People<", ">Board<", "Meet people",
                "to the board", "Edit my office", "View my office"):
        assert old not in pages
