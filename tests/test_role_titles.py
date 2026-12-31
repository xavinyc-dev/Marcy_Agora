"""The role line says whether a fellow is in software or data."""

import pytest

from src import offices
from tests.test_offices import log_in


@pytest.mark.parametrize("role, cohort, title", [
    ("fellow", "Allagi", "SWE Fellow"),
    ("fellow", "Telos", "SWE Fellow"),
    ("fellow", "Artemis", "DA Fellow"),
    ("fellow", "Unlisted", "Fellow"),
    ("alumni", "Telos", "Alumni"),
    ("staff", None, "Staff"),
])
def test_role_title(role, cohort, title):
    assert offices.role_title(role, cohort) == title


def test_pages_show_the_track(client, make_user):
    """Home, the office and People all say it."""
    make_user("Ana Reyes", cohort="Telos")
    ben = make_user("Ben Okafor", cohort="Artemis")
    log_in(client)
    assert "SWE Fellow" in client.get("/").text
    assert "DA Fellow · Artemis" in client.get("/people").text
    assert "DA Fellow · Artemis" in client.get(f"/office/{ben}").text
