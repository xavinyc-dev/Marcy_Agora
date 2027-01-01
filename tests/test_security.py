"""Guessing limits, sessions, request sizes, headers and settings."""

import asyncio
import hashlib
import json
import time
from base64 import b64encode
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace

import pytest
from itsdangerous import TimestampSigner

from src import auth, config, db, security, seed, sessions
from src.main import create_app
from tests.conftest import FormClient

PASSWORD = "Sunflower-42!"
EMAIL = "ana.example@example.com"


@pytest.fixture
def ana(make_user):
    return make_user("Ana Example")


@pytest.fixture
def app(settings, conn):
    return create_app(settings)


def visitor(app, address="10.0.0.1", **more):
    return FormClient(app, follow_redirects=False, client=(address, 50000), **more)


def log_in(client, email=EMAIL, password=PASSWORD):
    return client.post("/login", data={"email": email, "password": password})


def logged_in(app, **more):
    client = visitor(app, **more)
    assert log_in(client).status_code == 303
    return client


def replay(app, client):
    """A new browser holding a copy of this one's cookie."""
    thief = visitor(app)
    thief.cookies.set("session", client.cookies.get("session"))
    return thief


# --- Guessing ---

def at_once(app, url, data, times=20):
    clients = [visitor(app) for _ in range(times)]
    forms = [{**data, "csrf_token": c.token()} for c in clients]
    with ThreadPoolExecutor(times) as pool:
        return list(pool.map(
            lambda pair: pair[0].post(url, data=pair[1]).status_code,
            zip(clients, forms)))


def slowly(monkeypatch, name):
    """Count calls, and take long enough that other requests catch up."""
    real, calls = getattr(auth, name), []

    def counted(*args):
        calls.append(1)
        time.sleep(0.2)
        return real(*args)

    monkeypatch.setattr(auth, name, counted)
    return calls


def test_simultaneous_passwords_cannot_pass_the_limit(app, ana, monkeypatch):
    checked = slowly(monkeypatch, "check_password")
    codes = at_once(app, "/login", {"email": EMAIL, "password": "Wrong-pass1!"})
    assert len(checked) == auth.MAX_TRIES
    assert sorted(set(codes)) == [400, 429]


def test_simultaneous_invite_codes_cannot_pass_the_limit(app, monkeypatch):
    checked = slowly(monkeypatch, "role_for")
    codes = at_once(app, "/signup", {"code": "guess"})
    assert len(checked) == auth.MAX_TRIES
    assert codes.count(429) == 20 - auth.MAX_TRIES


def test_one_address_trying_many_emails_is_stopped(app, ana):
    attacker = visitor(app)
    codes = [log_in(attacker, f"someone{n}@example.com").status_code
             for n in range(auth.MAX_PER_ADDRESS + 3)]
    assert codes == [400] * auth.MAX_PER_ADDRESS + [429] * 3
    assert log_in(visitor(app, "10.0.0.2")).status_code == 303


def test_successful_logins_never_use_up_the_shared_allowance(app, ana):
    # Many people on one campus network, all typing the right password.
    codes = {log_in(visitor(app)).status_code
             for _ in range(auth.MAX_PER_ADDRESS + 3)}
    assert codes == {303}


def test_one_address_cannot_lock_someone_out_elsewhere(app, ana):
    attacker = visitor(app, "10.0.0.9")
    for _ in range(30):
        log_in(attacker, password="Wrong-pass1!")
    assert log_in(attacker).status_code == 429
    assert log_in(visitor(app)).status_code == 303


def test_guesses_spread_over_addresses_are_still_capped(app, ana):
    for n in range(auth.MAX_PER_EMAIL):
        address = f"10.0.1.{n // auth.MAX_TRIES}"
        assert log_in(visitor(app, address), password="Wrong-pass1!").status_code == 400
    assert log_in(visitor(app, "10.0.2.1")).status_code == 429


def test_a_refused_try_is_not_counted(conn):
    limits = {"login:x": 1}
    assert auth.reserve_try(conn, limits, 1000)
    for _ in range(5):
        assert auth.reserve_try(conn, limits, 1100) is None
    assert auth.reserve_try(conn, limits, 1000 + auth.WINDOW)


# --- Sessions ---

def test_a_copied_cookie_stops_working_after_logout(app, ana):
    client = logged_in(app)
    thief = replay(app, client)
    assert thief.get("/board").status_code == 200
    client.post("/logout")
    assert thief.get("/board").headers["location"] == "/login"


def test_logout_ends_only_that_login(app, ana):
    laptop, phone = logged_in(app), logged_in(app)
    laptop.post("/logout")
    assert phone.get("/board").status_code == 200


def test_a_cookie_does_not_work_on_another_database(
        app, ana, settings, tmp_path):
    other_settings = replace(settings, db_path=str(tmp_path / "other.db"))
    other = create_app(other_settings)  # same SECRET_KEY
    other_conn = db.connect(other_settings.db_path)
    auth.sign_up(other_conn, other_settings, first_name="Other",
                 last_name="Person", email="other@example.com",
                 password=PASSWORD, code=settings.fellow_code, cohort="Telos")
    other_conn.close()
    assert replay(other, logged_in(app)).get("/board").status_code == 303


def test_a_login_expires_however_much_it_is_used(app, ana, conn):
    before = time.time()
    client = logged_in(app)
    ends = conn.execute("SELECT expires_at FROM sessions").fetchone()[0]
    assert before + sessions.LIFETIME <= ends <= time.time() + sessions.LIFETIME
    client.get("/board")
    client.get("/board/new")
    assert conn.execute("SELECT expires_at FROM sessions").fetchone()[0] == ends
    with conn:
        conn.execute("UPDATE sessions SET expires_at = ?", (time.time() - 1,))
    assert client.get("/board").status_code == 303


def test_logging_in_again_replaces_the_old_session(app, ana, conn):
    client = logged_in(app)
    old = replay(app, client)
    assert log_in(client).status_code == 303
    assert old.get("/board").status_code == 303
    assert conn.execute("SELECT COUNT(*) FROM sessions").fetchone()[0] == 1


def test_the_database_keeps_only_a_hash_of_the_token(conn, ana):
    token = sessions.create(conn, ana)
    stored = conn.execute("SELECT token_hash FROM sessions").fetchone()[0]
    assert token not in stored
    assert stored == hashlib.sha256(token.encode()).hexdigest()


def test_an_old_style_cookie_no_longer_logs_in(app, ana, settings):
    data = b64encode(json.dumps({"user_id": ana}).encode())
    client = visitor(app)
    client.cookies.set(
        "session", TimestampSigner(settings.secret_key).sign(data).decode())
    assert client.get("/board").status_code == 303


def test_a_demo_database_the_app_has_opened_can_still_be_seeded(
        settings, tmp_path):
    path = str(tmp_path / "demo.db")
    create_app(replace(settings, db_path=path))
    demo = db.connect(path)
    assert seed.seed(demo, settings)
    sessions.create(demo, 1)
    assert seed.seed(demo, settings) is None
    demo.close()


# --- Request sizes ---

def send_through_limit(chunks, headers=()):
    """Feed a body to the limit in pieces. Returns what happened."""
    waiting = [{"type": "http.request", "body": chunk, "more_body": True}
               for chunk in chunks] + [{"type": "http.request", "body": b""}]
    sent, received = [], []

    async def app(scope, receive, send):
        body, more = b"", True
        while more:
            message = await receive()
            body += message.get("body", b"")
            more = message.get("more_body", False)
        received.append(body)

    async def receive():
        return waiting.pop(0)

    async def send(message):
        sent.append(message)

    scope = {"type": "http", "path": "/login", "headers": list(headers)}
    asyncio.run(security.BodyLimit(app, max_bytes=100)(scope, receive, send))
    status = sent[0]["status"] if sent else None
    return status, received, len(waiting)


def test_a_streamed_body_is_cut_off_as_soon_as_it_is_too_big():
    status, received, left = send_through_limit([b"x" * 40] * 50)
    assert status == 413 and received == []
    assert left > 40  # it stopped reading instead of taking everything


def test_a_false_content_length_does_not_get_around_the_limit():
    status, received, _ = send_through_limit(
        [b"x" * 101], headers=[(b"content-length", b"5")])
    assert status == 413 and received == []


def test_a_declared_oversize_is_refused_without_reading():
    status, _, left = send_through_limit(
        [b"x"], headers=[(b"content-length", b"101")])
    assert status == 413 and left == 2


def test_a_body_within_the_limit_arrives_whole():
    status, received, _ = send_through_limit([b"a" * 50, b"b" * 50])
    assert status is None and received == [b"a" * 50 + b"b" * 50]


@pytest.mark.parametrize("url", ["/login", "/signup", "/board"])
def test_large_requests_are_refused_before_the_form_is_read(app, url):
    big = b"x" * (security.MAX_BODY + 1)
    client = visitor(app)
    assert client.request("POST", url, content=big).status_code == 413
    assert client.request("POST", url, content=iter([big])).status_code == 413


def test_the_longest_allowed_post_still_fits(app, ana):
    client = logged_in(app)
    response = client.post("/board", data={
        "type": "Social", "title": "😀" * 100, "body": "😀" * 2000,
        "topic": "Other", "link": ""})
    assert response.status_code == 303


# --- Headers and production ---

@pytest.mark.parametrize("url", ["/login", "/", "/static/style.css", "/nothing"])
def test_security_headers_are_on_pages_files_and_errors(app, url):
    headers = visitor(app).get(url).headers
    assert headers["x-content-type-options"] == "nosniff"
    assert headers["x-frame-options"] == "DENY"
    assert headers["referrer-policy"] == "same-origin"
    assert "frame-ancestors 'none'" in headers["content-security-policy"]
    assert "strict-transport-security" not in headers


def test_a_refused_large_request_has_the_headers_too(app):
    response = visitor(app).request(
        "POST", "/login", content=b"x" * (security.MAX_BODY + 1))
    assert response.headers["x-frame-options"] == "DENY"


def test_local_cookies_work_over_http(app, ana):
    cookie = log_in(visitor(app)).headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=lax" in cookie
    assert "secure" not in cookie


def test_production_cookies_are_https_only(settings, ana):
    live = create_app(replace(settings, production=True))
    client = visitor(live, base_url="https://testserver")
    response = log_in(client)
    assert "secure" in response.headers["set-cookie"].lower()
    assert response.headers["strict-transport-security"].startswith("max-age=")


# --- Settings ---

GOOD = {"SECRET_KEY": "0123456789abcdef0123456789abcdef",
        "FELLOW_CODE": "fellow-code-1234", "ALUMNI_CODE": "alumni-code-1234",
        "STAFF_CODE": "staff-code-12345"}


def load(monkeypatch, **values):
    monkeypatch.setattr(config, "load_dotenv", lambda *a, **k: None)
    monkeypatch.delenv("APP_ENV", raising=False)
    for name, value in {**GOOD, **values}.items():
        monkeypatch.setenv(name, value)
    return config.load_settings()


@pytest.mark.parametrize("name, value", [
    ("SECRET_KEY", "s"), ("SECRET_KEY", GOOD["SECRET_KEY"][:31]),
    ("SECRET_KEY", "a" * 64), ("FELLOW_CODE", "f"),
    ("ALUMNI_CODE", "short-code1"), ("STAFF_CODE", "1" * 20),
])
def test_weak_secrets_stop_the_app_without_being_printed(monkeypatch, name, value):
    with pytest.raises(RuntimeError, match=name) as stopped:
        load(monkeypatch, **{name: value})
    if len(value) > 3:
        assert value not in str(stopped.value)


def test_development_is_the_default(monkeypatch):
    assert load(monkeypatch).production is False


def test_production_is_switched_on_by_name(monkeypatch):
    assert load(monkeypatch, APP_ENV="production").production is True


def test_a_misspelled_mode_stops_the_app(monkeypatch):
    with pytest.raises(RuntimeError, match="APP_ENV"):
        load(monkeypatch, APP_ENV="prod")


def test_a_visitor_who_gives_up_mid_upload_causes_no_server_error(app):
    waiting = [{"type": "http.request", "body": b"email=a", "more_body": True},
               {"type": "http.disconnect"}]
    scope = {"type": "http", "asgi": {"version": "3.0"}, "http_version": "1.1",
             "method": "POST", "scheme": "http", "path": "/login",
             "raw_path": b"/login", "query_string": b"", "root_path": "",
             "headers": [], "client": ("10.0.0.1", 50000),
             "server": ("testserver", 80)}

    async def receive():
        return waiting.pop(0) if waiting else {"type": "http.disconnect"}

    async def send(message):
        pass

    asyncio.run(app(scope, receive, send))
