"""Forms only work when they come from our own pages.

Another website can make your browser send a form here, but it can't read our
pages, so it can't know the secret token each form must carry.
"""

import pytest
from fastapi.testclient import TestClient


def signup_data(settings, **changes):
    data = dict(first_name="Ana", last_name="Reyes", email="ana@example.com",
                password="Sunflower-42!", code=settings.fellow_code,
                cohort="Allagi")
    return {**data, **changes}


def raw_post(client, url, data):
    """A POST without the token being added for us."""
    return TestClient.post(client, url, data=data)


@pytest.mark.parametrize("path", ["/login", "/signup"])
def test_every_form_carries_a_token(client, path):
    """Each page with a form includes a hidden token."""
    assert 'name="csrf_token" value="' in client.get(path).text


@pytest.mark.parametrize("token", [None, "", "guess", "né"])
def test_signup_without_the_right_token_makes_no_account(
        client, conn, settings, token):
    """A missing or wrong token is refused and nothing is saved."""
    client.get("/signup")
    data = signup_data(settings)
    if token is not None:
        data["csrf_token"] = token
    assert raw_post(client, "/signup", data).status_code == 403
    assert conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0


def test_another_visitors_token_is_refused(client, settings):
    """A token only works with the cookie it was made for."""
    stolen = client.token()
    client.cookies.clear()
    client.get("/signup")
    data = signup_data(settings, csrf_token=stolen)
    assert raw_post(client, "/signup", data).status_code == 403


def test_logout_needs_the_token(client, settings):
    """Another site can't log you out."""
    client.post("/signup", data=signup_data(settings))
    assert raw_post(client, "/logout", {}).status_code == 403
    assert client.get("/").status_code == 200


def test_login_changes_the_token(client, settings):
    """The token from before logging in stops working afterwards."""
    before = client.token()
    client.post("/signup", data=signup_data(settings))
    assert client.token() not in ("", before)


def test_refusal_is_explained(client):
    """The person is told what to do."""
    response = raw_post(client, "/logout", {})
    assert "page was out of date" in response.text
