import re

import pytest
from fastapi.testclient import TestClient

from src import auth, db
from src.config import Settings
from src.main import create_app


@pytest.fixture
def settings(tmp_path):
    # A throwaway database per test, and made-up secrets.
    return Settings(
        db_path=str(tmp_path / "test.db"),
        secret_key="test-secret",
        fellow_code="fellow-code",
        alumni_code="alumni-code",
        staff_code="staff-code",
    )


@pytest.fixture
def conn(settings):
    connection = db.connect(settings.db_path)
    db.init(connection)
    yield connection
    connection.close()


class FormClient(TestClient):
    """Posts forms as a browser does: with the token from the page."""

    def post(self, url, data=None, **more):
        data = dict(data or {})
        data.setdefault("csrf_token", self.token())
        return super().post(url, data=data, **more)

    def token(self) -> str:
        found = re.search(r'name="csrf_token" value="([^"]+)"',
                          self.get("/login").text)
        return found[1] if found else ""


@pytest.fixture
def client(settings):
    return FormClient(create_app(settings), follow_redirects=False)


@pytest.fixture
def make_user(conn, settings):
    def make(name, role="fellow", cohort="Allagi"):
        first, _, last = name.partition(" ")
        return auth.sign_up(
            conn,
            settings,
            first_name=first,
            last_name=last or "Example",
            email=f"{name.lower().replace(' ', '.')}@example.com",
            password="Sunflower-42!",
            code=getattr(settings, f"{role}_code"),
            cohort=cohort,
        )

    return make
